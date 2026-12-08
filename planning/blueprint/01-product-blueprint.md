# Back-Office AI Clerk: Product Blueprint for a SaaS and a VC-Ready MVP

Nov 24, 2026 · @Harsh

Second round, on agents, the screens and live data: Agents, terminal and live data

Third round, on where real data comes from and how to mix it with simulated data: Data plan: real and synthetic

## Bottom line

We cannot out-feature the incumbents, so we should not try. We can win by serving the firms they skip, proving our accuracy in public, and being live in a day instead of a long IT project.

- **The idea is validated, and crowded at the top.** Duco, SmartStream, Broadridge and Xceptor already sell AI agents for post-trade work to large banks, and investors funded several AI back-office startups in 2026.

- **The gap is the long tail.** Smaller asset managers, brokers and trading firms still run on spreadsheets and email, and surveys show they are the least ready for the EU and UK move to one-day settlement (T+1) on 11 October 2027.

- **Our wedge:** an AI clerk that a small operations team can switch on without an IT project, that never acts on a doubtful result, and whose error rate is measured and published.

- **First customers should be firms we can actually reach.** The proposal is FX and CFD brokers first, through warm contacts in Dubai (to confirm), and small buy-side firms second. This is a hypothesis to test with interviews before we build anything segment-specific.

- **Honest odds.** As a course prototype this is very achievable. As a venture it becomes fundable only when two or three real firms run it on their own data. Simulated data alone will not raise money.

Throughout this doc, **MVP** means needed for the investor demo with design partners, **v1** means needed before charging customers broadly, and **Later** means after the first paying customers. The product needs a new name: “E-Clerk” is too close to eClerx, so this doc just says “the product”.

## Where we are really different

Feature by feature we are not different: every function we planned is already on sale. Our real differences are who we serve, how we prove trust, how fast a customer gets value, and the data we could collect that others cannot.

**What is already on sale**

| What we planned                               | Who sells it today                                                                                                                                                                                                                                                                                                                                                                                                  | Note                                                                                                        |
|-----------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|
| Reading confirmations from PDFs and emails    | [Xceptor Confirmations Agent](https://www.xceptor.com/hubfs/Xceptor%20Confirmations%20Agents.pdf)                                                                                                                                                                                                                                                                                                                   | Sold as needing no templates                                                                                |
| Matching and reconciliation                   | [Duco](https://www.comparethecloud.net/news/duco-opens-agentic-post-trade-platform-to-financial-services-as-settlement-windows-shrink/), SmartStream, [DTCC CTM](https://www.dtcc.com/institutional-trade-processing/itp/ctm)                                                                                                                                                                                       | Duco reports 20 billion transactions a month across 200+ clients                                            |
| AI agents that investigate and resolve breaks | [SmartStream](https://www.assetservicingtimes.com/assetservicesnews/industryarticle.php?article_id=18357), [Duco](https://fintech.global/2026/05/27/duco-launches-agentic-operations-platform-for-finance/), [Broadridge OpsGPT](https://www.broadridge.com/press-release/2025/broadridge-enhances-opsgpt)                                                                                                          | SmartStream's September 2026 release resolves exceptions on its own                                         |
| Predicting failed settlements                 | Broadridge, [Clearstream](https://www.clearstream.com/clearstream-en/securities-services/data-and-digital-solutions/data-solutions/settlement-dashboard-and-prediction), [AccessFintech](https://www.securitiesfinancetimes.com/securitieslendingnews/regulationarticle.php?article_id=225641), Deutsche Bank                                                                                                       | AccessFintech claims 30% fewer fails for Citi and J.P. Morgan                                               |
| Chasing counterparties without email          | [Taskize](https://www.taskize.com/platform)                                                                                                                                                                                                                                                                                                                                                                         | Claims about 1 day to resolve a query, against 3.5 days by email                                            |
| Settlement-instruction (SSI) data             | [DTCC ALERT](https://www.dtcc.com/institutional-trade-processing/itp/alert)                                                                                                                                                                                                                                                                                                                                         | The largest shared SSI database                                                                             |
| Reconciliation for FX and CFD brokers         | [Aurum Solutions](https://www.financemagnates.com/forex/doo-clearing-automates-reconciliations-aims-to-save-2-hours-daily/), broker back-office suites                                                                                                                                                                                                                                                              | Aurum's client Doo Clearing reports 92% less reconciliation time                                            |
| New AI-native startups                        | [Sellara](https://runtimewire.com/article/startup-spotlight-sellara-is-building-ai-agents-for-the-work-after-a-wall-street), [FopsAI](https://app.dealroom.co/companies/fopsai), [Five Bells](https://pulse2.com/five-bells-seed-financing-raised-to-expand-digital-asset-post-trade-infrastructure-platform/), [Nomerra](https://www.unite.ai/nomerra-raises-2m-to-prevent-private-markets-next-paperwork-crisis/) | Sellara: former Citi bankers, backed by a16z Speedrun, building agents for trade capture and reconciliation |
| People doing the work for you                 | [eClerx](https://eclerx.com/) and other outsourcers                                                                                                                                                                                                                                                                                                                                                                 | A services model, not software                                                                              |

**Stop claiming these as differences.** Each one is true of us, but also true of someone bigger:

- “AI reads any document” (Xceptor says the same).

- “An AI agent investigates breaks” (Duco, SmartStream, Broadridge).

- “We predict settlement fails” (at least four providers).

- “Runs on your own machines” (SmartStream runs on hardware clients already own).

- “A human stays in the loop” and “provable accuracy” (everyone says the first; [Duco says the second](https://financialit.net/news/artificial-intelligence/duco-launches-first-agentic-operations-platform-financial-services)).

**Where the incumbents are weak, and what we do about it**

| \#  | Their weak spot                                                    | Evidence                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | What we do differently                                                                                                                                                                                                            | Can they copy it?                                                                                   |
|-----|--------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------|
| 1   | Built and sold for the largest institutions                        | The manual-exception problem is worst at smaller, less automated firms ([Swift](https://www.swift.com/de/node/310326)). Firms under about \$50bn in assets tolerate more manual work on tighter budgets ([The TRADE](https://www.thetradenews.com/?p=108721)). Smaller firms trail on T+1 readiness ([Euronext](https://www.euronext.com/en/news/t1-programme-second-readiness-survey-shows-progress-across-europe-clear-gaps-fill)). About half of firms have not automated settlement instructions ([DTCC in Funds Europe](https://funds-europe.com/getting-settlement-ready-for-europe-t1/)) | A product for an operations team of 3 to 20 people: self-serve, monthly price, no IT project                                                                                                                                      | Yes, if they choose to move down-market. Our defence is speed and price                             |
| 2   | Racing toward AI that acts alone, while buyers worry about control | Only 11% of post-trade firms run agentic AI in production, and data privacy and security is the top barrier ([Deutsche Bank, citing ValueExchange and ISSA](https://flow.db.com/Topics/trust-and-securities-services/five-questions-on-ai-in-custody-clearing-and-fund-services)). Duco's own CEO worries users will approve without reading ([A-Team Insight](https://a-teaminsight.com/blog/duco-maps-a-path-towards-agentic-post-trade-operations/))                                                                                                                                         | **Earned autonomy:** the AI starts in suggest-only mode. One narrow break type at a time can be switched to auto-close, only after a measured track record, with a stated error limit and automatic switch-off if accuracy drifts | Easy technically, awkward for vendors whose pitch is autonomy. We must show numbers, not adjectives |
| 3   | Results are vendor-reported                                        | The 30% and 92% figures above, and the one-day claim from Taskize, all come from the sellers or their clients                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | **Open test bench:** a public simulator, a locked test set, simple baselines, and our own scores published, including failures                                                                                                    | Unlikely to want to. It gives us credibility more than revenue                                      |
| 4   | Sold with an implementation project                                | We have not measured how long incumbent roll-outs take; this is from how enterprise software is sold                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | **One-day start:** connect an inbox and upload two files, get a first reconciliation the same day. A target, not yet proven                                                                                                       | Partly                                                                                              |
| 5   | Shared networks exist only among the giants                        | AccessFintech's results come from Citi and J.P. Morgan; DTCC serves the institutional core                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | **Break-pattern network:** what the system learns about one counterparty's habits helps every customer, using anonymised patterns only. Needs dozens of customers to matter                                                       | Hard to copy once we have the data, easy before                                                     |

**Verdict.** Three differences can be real within a year: focus on the long tail, earned autonomy with published numbers, and the one-day start. The network is the long-term moat, but it only exists after customers do.

## Who we sell to first

Start with FX and CFD brokers. We can reach them, UK-regulated ones must reconcile client money every business day, and we expect them to decide faster than banks, which the interviews must confirm. Keep small buy-side firms as the second market. Their T+1 date is under a year away, so we will most likely reach them after it, not before.

| Option                                                                                 | Their pain                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Why now                                                                                                                                                                                                                                   | Can we reach them?                                      | Who else sells to them                                   | Main risk                                                                                    |
|----------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------|----------------------------------------------------------|----------------------------------------------------------------------------------------------|
| **A. FX, CFD and multi-asset brokers** (recommended first)                             | They must reconcile trades against the trading platform and the liquidity provider, deposits and withdrawals against payment providers and banks, and partner commissions, which often end up in spreadsheets ([Track360 operator guide](https://www.track360.io/blog/forex-broker-back-office-software-reporting-operator-guide-2026)). UK-regulated firms must reconcile client money internally every business day ([FCA CASS 7.16](https://handbook.fca.org.uk/handbook/CASS/7/16.html)) | Retail FX and CFD activity is at a record, with 7.4 million active accounts in Q1 2026 ([Finance Magnates](https://www.financemagnates.com/forex/analysis/74-million-active-accounts-retail-fxcfd-client-base-hits-new-high-in-q1-2026/)) | Warm: contacts in Dubai's broker community (to confirm) | Aurum Solutions, broker back-office suites, spreadsheets | Smaller contracts; the pain is unverified until we interview; sell only to regulated brokers |
| **B. Small and mid-size asset managers, wealth managers and brokers in the EU and UK** | Allocations and confirmations still handled manually. 56% of firms may be late issuing them on trade date by end-2026, and in early 2026 only 19% of asset managers had a formal T+1 plan ([PwC on the EU readiness survey](https://blogs.pwc.de/en/regulatory/article/253440/eu-t1-from-roadmap-to-execution/))                                                                                                                                                                             | A fixed date: 11 October 2027. T+1 removes over 80% of the time available to fix errors ([The TRADE](https://www.thetradenews.com/?p=102629))                                                                                             | Cold: no contacts, long security reviews                | DTCC CTM, Xceptor, Taskize, Sellara and others           | We arrive late and they choose known vendors                                                 |
| **C. Outsourcers and training**                                                        | They hire and train operations analysts in bulk: eClerx's delivery headcount grew 16.9% to 22,518 in a year ([City AM](https://www.cityam.com/eclerxs-fy26-revenue-at-inr-4217-4-crore-up-by-22-6-q4-fy26-revenue-at-inr-1135-4-crore-up-by-23-9/)). Our simulator could train analysts, and the product could make each one faster                                                                                                                                                          | They are adopting agentic AI now                                                                                                                                                                                                          | Cold to lukewarm                                        | Their own in-house AI platforms                          | They build it themselves; slow buying                                                        |

**Later markets:** digital-asset firms, proprietary trading firms, and payment firms, where 84% still rely heavily on manual work and spreadsheets for reconciliation ([Treasury Today, AutoRek survey](https://treasurytoday.com/?p=95464)).

**How big is option A?** There is no reliable public count of brokers: aggregator sites quote anything from 1,200 to 5,800, so we must size it ourselves. Two facts help. Finance Magnates Intelligence tracks trading volumes for [265 brokers](https://www.financemagnates.com/forex/finance-magnates-intelligence-expands-broker-volumes-coverage-to-265-brokers/), a floor for sizeable firms. And 85.2% of brokers use a MetaTrader platform ([FX News Group](https://fxnewsgroup.com/forex-news/platforms/what-platforms-are-brokers-using-in-2025)), so one connector covers most of the market.

**One engine, two packs.** The course prototype stays as planned: the securities pack, on simulated trades built on real public facts, with MT5 demo files as a first real test. The startup MVP would be a broker pack on real partner data. Both sit on the same engine, but the second pack is real extra work, so we build it only if the interviews below say yes.

**Test before building.** Hold 10 to 15 interviews with broker operations or finance heads. Ask which reconciliation they do every day, in what tool, how long it takes, what goes wrong and what they would pay to fix it.

- **Go:** at least 3 firms say they would pilot and will share anonymised sample files.

- **No-go:** switch to option B or C before writing segment-specific code.

## Product functions

<img src="./images-01-product-blueprint/media/image1.png" style="width:6in;height:4.00893in" alt="Product map · 7 functions, 4 layers" />

Product map · 7 functions, 4 layers

Data flows through the seven functions in order, from connecting a customer's inbox and files to proving the work was done right. The four layers underneath apply to every function. Approval checks and audit trails are standard, and rivals have them too. The parts of the trust layer that are ours to prove are the stated error limit and earned autonomy.

## Engine features

The engine has seven functions, and the MVP needs a thin version of every one of them rather than a deep version of two. Each table lists what to build and when.

### 1. Connect: get the data in

| Feature                       | What it does                                                                                                      | Phase                   |
|-------------------------------|-------------------------------------------------------------------------------------------------------------------|-------------------------|
| Shared inbox reader           | The customer forwards or copies emails to one address; the product picks up confirmations, statements and replies | MVP                     |
| File upload and secure folder | CSV, Excel and PDF files by upload or SFTP                                                                        | MVP                     |
| Duplicate and late-file guard | Spots the same file sent twice, half-delivered files and files that did not arrive                                | MVP                     |
| Trading-platform connector    | Pulls trades, positions and balance operations from MT4 and MT5 (Manager API) and cTrader                         | MVP for the broker pack |
| Bank and payment feeds        | Bank statements and payment-provider settlement reports                                                           | v1                      |
| Market messages               | SWIFT and ISO 20022 confirmations and statements, FIX drop copies                                                 | Later                   |

### 2. Understand: turn mess into clean records

| Feature                                 | What it does                                                                                                          | Phase |
|-----------------------------------------|-----------------------------------------------------------------------------------------------------------------------|-------|
| Document reader                         | A layout-aware model plus OCR pulls fields out of PDFs and emails, with a confidence score on every field             | MVP   |
| Auto-mapper                             | Works out which column means what in any spreadsheet and maps it to our standard format; a person confirms once       | MVP   |
| Name and symbol resolver                | Knows that “XAUUSD.m”, “GOLD” and “XAU/USD” are one instrument, and that two spellings of a firm are one counterparty | MVP   |
| Unit, time-zone and currency normaliser | Lots to units, server time to one clock, currency conversion; all in plain code                                       | MVP   |
| Version handling                        | Amended and cancelled documents replace the right earlier version; every version is kept                              | v1    |
| Multilingual reading                    | Documents in Arabic, Chinese, Spanish and other languages                                                             | Later |

### 3. Match: pair the records

| Feature                               | What it does                                                           | Phase |
|---------------------------------------|------------------------------------------------------------------------|-------|
| Exact rules                           | Obvious pairs are matched by plain code, with no AI                    | MVP   |
| Learned pair scorer                   | A LightGBM model scores how likely two records are the same trade      | MVP   |
| Three answers                         | Matched, not matched, or not sure. “Not sure” always goes to a person  | MVP   |
| Tolerances and calendars              | Each customer's rounding rules, holidays and cut-off times             | MVP   |
| One-to-many matching                  | One order against several fills or part-fills                          | MVP   |
| Netted matching                       | Many client trades against one net position at the liquidity provider  | v1    |
| Three-way reconciliation              | Platform, provider and bank or custodian in one view                   | v1    |
| Cash, position and fee reconciliation | Balances, open positions, commissions, swaps and fees, not only trades | v1    |

### 4. Triage: decide what deserves attention

| Feature                    | What it does                                                              | Phase |
|----------------------------|---------------------------------------------------------------------------|-------|
| False-break filter         | Separates timing and reference-data noise from real problems              | MVP   |
| Break classifier           | Names the type: price, quantity, fee, date, account, missing or duplicate | MVP   |
| Money-and-deadline ranking | Orders the queue by amount at risk and time left                          | MVP   |
| Pattern grouping           | Collapses 40 breaks with one cause into one case                          | v1    |
| Deadline clocks and alerts | Warns before a cut-off is missed                                          | v1    |

### 5. Investigate: find the cause

| Feature              | What it does                                                                                                                         | Phase       |
|----------------------|--------------------------------------------------------------------------------------------------------------------------------------|-------------|
| Investigator agent   | An LLM agent with tools: look up records, check fee schedules and payment details, check calendars, and run exact arithmetic in code | MVP (basic) |
| Evidence pack        | The two records side by side, the source document, and the difference highlighted                                                    | MVP         |
| Rulebook search      | Finds and cites the rule or contract clause it relied on                                                                             | v1          |
| Similar past cases   | “The last five breaks like this were timing differences”                                                                             | v1          |
| Ask in plain English | “Show EUR breaks over 1 million with provider X”                                                                                     | v1          |

### 6. Resolve: fix it, with a person in charge

| Feature                 | What it does                                                                             | Phase |
|-------------------------|------------------------------------------------------------------------------------------|-------|
| Drafted messages        | An email to the counterparty, pre-filled with the evidence; a person sends it            | MVP   |
| Proposed corrections    | A suggested booking fix or adjustment; a person approves it                              | MVP   |
| Two-person approval     | A second approver for high-value or money-moving items                                   | v1    |
| Reply tracking          | Reads the counterparty's answer, updates the case and chases if there is silence         | v1    |
| Counterparty magic link | The other side confirms or corrects a field on a secure web page, with no account needed | v1    |
| Rule proposals          | “This break recurs every day; approve this rule to handle it”                            | Later |

### 7. Prove: show it was done right

| Feature                      | What it does                                                                                 | Phase |
|------------------------------|----------------------------------------------------------------------------------------------|-------|
| Audit trail                  | Every input, model output, tool call and human decision is saved                             | MVP   |
| Replay                       | Re-run any past day exactly as the system saw it                                             | MVP   |
| Accuracy report              | Auto-match rate, wrong-match rate against the stated limit, and the share sent to people     | MVP   |
| Regulator packs              | One-click reports, such as daily client-money reconciliation records or settlement penalties | v1    |
| Model cards and drift alarms | What each model is, how it was tested, and a warning when accuracy drops                     | v1    |

### Across all seven: predict, prevent and learn

| Feature                        | What it does                                                                           | Phase                       |
|--------------------------------|----------------------------------------------------------------------------------------|-----------------------------|
| Anomaly watch                  | Flags an extra zero, an off-market price or a duplicate booking                        | MVP (rules), v1 (model)     |
| Payment-detail and fraud watch | Flags changed bank or settlement details, especially by email shortly before a payment | MVP (basic rule), v1 (full) |
| Fail forecaster                | Predicts which trades may not settle in time, and the money at risk                    | v1 (securities pack)        |
| Active learning                | Sends the model's least-sure cases to people first, so it learns faster                | v1                          |
| Earned autonomy                | Auto-close for one narrow break type at a time, after a measured track record          | v1                          |

## SaaS features

A working engine becomes a product firms can buy once it has four things: safe separation between customers, a setup a customer can do alone, proof of security, and a way to charge.

| Area                        | What to build                                                                                                                      | Phase                                |
|-----------------------------|------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------|
| Customer separation         | Each customer's data kept apart with its own encryption key. Later, a private mode that runs inside the customer's own cloud       | v1 (private mode Later)              |
| Sign-in and roles           | Single sign-on, two-step login, and four roles: analyst, approver, admin and read-only auditor                                     | v1                                   |
| Onboarding                  | A guided setup, a sandbox with sample data, and “upload your Excel reconciliation and we rebuild it”                               | MVP with us on a call, v1 self-serve |
| Template packs              | Ready-made settings for each counterparty, liquidity provider or payment provider, reused across customers                         | v1                                   |
| Work queue                  | Assignment, comments, attachments, and notifications by email, Slack or Teams                                                      | MVP (basic), v1                      |
| Kill switch and shadow mode | One switch sends everything to the manual queue. Every new model runs silently beside the old one before it goes live              | MVP                                  |
| Monitoring                  | Accuracy and cost dashboards per customer, an uptime page, one-click rollback of a model                                           | v1                                   |
| API and integrations        | A public API, webhooks, exports to Excel and reporting tools                                                                       | v1                                   |
| Agent access                | A tool server (MCP) so a customer's own AI agents can use our functions through the same approval gate                             | Later                                |
| Billing and metering        | Usage counters, plans and invoices                                                                                                 | v1                                   |
| Security proof              | Encryption, backups, a penetration test, then a SOC 2 Type 1 report                                                                | v1                                   |
| Legal basics                | Terms, a data-processing agreement, a choice of data region, deletion on request, and no training on customer data without consent | v1                                   |

### Pricing: three models to test in interviews

- **Subscription by volume band.** Predictable and easy to buy.

- **Usage.** A price per matched record or per document read.

- **Outcome.** A price per break resolved. There is a precedent in customer support: Intercom charges [\$0.99 for each issue its AI resolves](https://stripe.com/customers/intercom-pricing), against roughly [\$10 to \$15 for a human-handled one](https://sacra.com/chat/h/ea6794a1-b8c6-4d1b-998d-0f9297e7fd59/).

The option to test first is a monthly base plus a fee per resolved break. We do not know the right price yet. Anchor it on time saved: one broker's reconciliation vendor reports [two hours saved a day](https://www.financemagnates.com/forex/doo-clearing-automates-reconciliations-aims-to-save-2-hours-daily/).

### What it costs to run

The AI is the cheap part; security proof and people's time are the real costs.

| Item                                        | Cost                                                                                                                                | Basis                                                                                                                                                                                                                                          |
|---------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Course prototype                            | \$0                                                                                                                                 | Free local models and open-source tools                                                                                                                                                                                                        |
| AI investigations, if we use a hosted model | About \$0.001 each with Claude Haiku 5.5, or about \$0.02 each with Claude Sonnet 5.5. So 1,000 a day costs about \$1 or \$22 a day | List prices of \$0.10 in / \$0.50 out and \$2 in / \$10 out per million tokens ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)). Assumes 6,000 tokens in and 1,000 out per investigation, which we must measure |
| Matching and triage models                  | Close to zero                                                                                                                       | Small models on ordinary servers                                                                                                                                                                                                               |
| Hosting at MVP scale                        | Tens to low hundreds of dollars a month                                                                                             | Rough estimate, not a quote                                                                                                                                                                                                                    |
| SOC 2 Type 1 security report                | \$15,000 to \$40,000 in the first year for a lean startup, in roughly 8 to 12 weeks                                                 | Vendor guides ([SOC2Auditors](https://soc2auditors.org/insights/soc-2-compliance-for-startups/), [B.D. Emerson](https://www.bdemerson.com/article/soc-2-for-startups)); treat as rough                                                         |
| Developer tools                             | A paid Claude plan per developer if the team builds with Claude Code                                                                | Check current plan prices                                                                                                                                                                                                                      |

## Full-bananas ideas

Fifteen bold bets, ranked. The first four are worth building early; the fifth is the long-term moat; the rest wait for customers.

| \#  | Idea                                    | What it is                                                                                                                                                                                                                                                                   | Why it could matter                                                                                           | Effort        | Phase                |
|-----|-----------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------|---------------|----------------------|
| 1   | **Earned autonomy**                     | The AI earns the right to act, one break type at a time. It starts suggest-only. After a measured run of correct calls on one narrow category, the customer may switch on auto-close for it, with a stated error limit, random spot-checks and automatic switch-off on drift | Answers the buyer's control worry directly, and is awkward for autonomy-first vendors to copy in their pitch  | Medium        | v1                   |
| 2   | **Counterparty magic link**             | Every chase email carries a secure link. The other side sees the mismatch and confirms or corrects a field, with no account                                                                                                                                                  | Each customer pulls its counterparties onto the product: built-in distribution and the seed of a network      | Medium        | v1                   |
| 3   | **Readiness scan**                      | Upload last month's files. The product replays them under one-day settlement cut-offs, triple volume or a provider outage, and returns a readiness score and where breaks would pile up                                                                                      | Weak moat, but the best sales tool we can build, and it reuses the simulator. Offer it free                   | Medium        | v1                   |
| 4   | **Open benchmark**                      | A public simulator, a locked test set and a leaderboard for post-trade AI agents                                                                                                                                                                                             | We set the yardstick others are measured by; brings credibility and inbound interest                          | Low to medium | Publish with the MVP |
| 5   | **Break-pattern network**               | Anonymised patterns shared across customers, such as “this provider posts swaps a day late”                                                                                                                                                                                  | A data network effect: the strongest long-term moat. Needs dozens of customers and a strict privacy design    | High          | Later                |
| 6   | **Pay per result, refund our mistakes** | A fee per resolved break, and a refund for any wrong automatic match                                                                                                                                                                                                         | A promise licence-based rivals struggle to match. Real financial risk, so cap it                              | Low to build  | Later                |
| 7   | **Counterparty scorecards**             | A score for operational behaviour: break rate, response time and statement quality per provider or broker                                                                                                                                                                    | A dataset nobody else has, and a report managers want. Legally sensitive: opt-in and aggregated only          | Medium        | Later                |
| 8   | **Agent firewall**                      | Customers bring their own AI agents; every action still passes our approval and error-limit gate                                                                                                                                                                             | Makes us the safety layer under other people's agents. Duco already exposes its tools to bank agents this way | Medium        | Later                |
| 9   | **Dispute pack**                        | One click builds the evidence bundle for a provider dispute, a partner-commission dispute or a chargeback                                                                                                                                                                    | Sticky daily use for brokers, where commission disputes cost partners' trust. Validate in interviews          | Medium        | v1, broker pack      |
| 10  | **Fix the cause, not the break**        | After recurring breaks, the agent proposes a repair to the symbol map, payment details or calendar, and counts the breaks prevented                                                                                                                                          | Turns the product from a cleaner into a preventer                                                             | Medium        | Later                |
| 11  | **Operations memory**                   | Captures how experienced staff solved odd cases and turns it into a searchable playbook                                                                                                                                                                                      | Reduces dependence on one senior person                                                                       | Low           | v1                   |
| 12  | **Clerk flight simulator**              | The simulator as a scored training game for new analysts, sold to outsourcers, graduate programmes and universities                                                                                                                                                          | Weak moat; possible early revenue, and with consent, data on how people solve breaks                          | Low to medium | Optional             |
| 13  | **Multilingual desk**                   | Reads and drafts counterparty messages in their language                                                                                                                                                                                                                     | Cheap to add, valuable outside English-speaking markets                                                       | Low           | Later                |
| 14  | **Approve from chat**                   | Approve, reject or ask questions from Slack or Teams                                                                                                                                                                                                                         | Convenience; raises daily use                                                                                 | Low           | Later                |
| 15  | **Practice-data product**               | Sell privacy-safe simulated post-trade data to vendors and banks for testing                                                                                                                                                                                                 | Small market, almost free to offer                                                                            | Low           | Later                |

**Ideas to reject:** AI that books or pays on its own, blockchain settlement, training our own large language model, and trading signals or anything front-office. Each adds risk or scope without helping the clerk.

## MVP for a VC fund

The MVP is one painful reconciliation, done end to end on a real firm's data, with numbers that prove it. Investors fund evidence that customers want it, not a feature list.

**In the MVP**

- One workflow for one segment, chosen after the interviews.

- Inbox and file upload, plus one trading-platform connector if the segment is brokers.

- The document reader and the auto-mapper.

- Matching with three answers, triage, a basic investigator, drafted messages, approval, audit trail, replay and the accuracy report. Also two simple rule-based alerts: odd amounts or prices, and changed bank details.

- Shadow mode: the product runs beside the firm's current process for about a month and changes nothing for them.

**Not in the MVP:** the fail forecaster, network features, single sign-on, billing, any automatic action, and a second asset class.

### Demo story (about five minutes)

1.  Forward three emails and upload two files.

2.  A document in a layout held out from training is read, with a confidence score on each field.

3.  Most records match. Show the count and the “not sure” pile.

4.  Open one “not sure” case and show why the system refused to guess.

5.  The agent investigates one real break: its steps on screen, the cause, and the rule it cites.

6.  A drafted email appears; approve it with one click.

7.  Change a bank detail in a test email; the product flags it.

8.  Replay yesterday, then show the accuracy report and the hours saved.

9.  Close with the design partners' real numbers.

### Proof numbers to collect

| Number                                        | Target                                     |
|-----------------------------------------------|--------------------------------------------|
| Design partners running it                    | 2 to 3                                     |
| Wrong automatic matches on real data          | 0, within the stated limit                 |
| Time from sign-up to first reconciliation     | Under one day                              |
| Partners who say they would pay               | At least 2, with a signed letter of intent |
| Records processed on real data                | To set with partners                       |
| Auto-match rate against their current process | To measure                                 |
| Hours saved per week                          | To measure                                 |
| Cost to serve one customer per month          | To measure                                 |

### Questions investors will ask

| Question                                              | Honest answer today                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | What would make it stronger                            |
|-------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------|
| Why won't Duco or SmartStream crush you?              | They sell enterprise contracts to the largest institutions; we sell to firms they do not serve. They could still move down-market                                                                                                                                                                                                                                                                                                                                                                                                                  | Named customers the incumbents ignored or priced out   |
| Why this team?                                        | Access to brokers in Dubai (to confirm), a working product, and a back-office practitioner advising                                                                                                                                                                                                                                                                                                                                                                                                                                                | An adviser or co-founder with years in operations      |
| Why now?                                              | One-day settlement reaches the EU and UK on 11 October 2027. Only 11% of post-trade firms run agentic AI in production. Investors funded AI back-office startups in 2026: [Stacks \$23m](https://siliconangle.com/2026/02/19/agentic-finance-automation-startup-stacks-raises-23m-funding/), [Saris \$28.8m](https://fintech.global/2026/06/01/saris-raises-28-8m-to-automate-bank-back-offices/), [Basis \$100m](https://siliconangle.com/2026/02/24/ai-accounting-startup-basis-secures-100m-1-15b-valuation-firms-adopt-agent-based-workflows/) | Our own customers saying it is urgent                  |
| How big is the market?                                | Unknown today. We size it bottom-up after the interviews, then expand from brokers to small buy-side and payment firms                                                                                                                                                                                                                                                                                                                                                                                                                             | A counted list of target firms and what they would pay |
| What is the moat?                                     | None yet. The plan is an earned-autonomy track record, counterparties joining through magic links, and break-pattern data                                                                                                                                                                                                                                                                                                                                                                                                                          | First counterparties joining through a link            |
| Will regulated firms trust a startup with their data? | Shadow mode on anonymised files first; private mode and a security report later                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | A finished penetration test and a dated SOC 2 plan     |
| Is the AI safe?                                       | It never acts alone, it states its error limit, and any day can be replayed                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Public benchmark results                               |

**Reality check.** Most investors will not fund on simulated data. The cheapest strong signal is two design partners and a signed letter of intent. Accelerators and angel investors are the realistic first step. Programmes worth looking into include Hub71, the DIFC Innovation Hub, Antler and Y Combinator; these are named from general knowledge, so check their current terms.

## Phases

<img src="./images-01-product-blueprint/media/image2.png" style="width:6in;height:4.95536in" alt="Roadmap · 5 phases, 4 gates" />

Roadmap · 5 phases, 4 gates

Phases 0 and 1 start now and run side by side. Phase 0 is the course project, and Phase 1 costs only time. Nothing in this roadmap has a date: a phase ends when its gate is passed, and if a gate fails, the team fixes the cause or changes segment before spending more. Gate C is the point where the MVP is ready to show investors, because it is the first proof on real data.

The tags in the feature tables map onto the phases: **MVP** features are built in Phase 2, **v1** in Phase 3 and **Later** in Phase 4. Phase 0 already builds most of the MVP engine, on simulated trades and MT5 demo files.

| Phase                        | What gets built                       | Data it runs on                                        | Money needed                                                                                                        |
|------------------------------|---------------------------------------|--------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------|
| 0 · Prove the engine         | The course prototype                  | Real public facts, simulated trades and MT5 demo files | \$0                                                                                                                 |
| 1 · Discover the customer    | Nothing; interviews only              | Anonymised sample files, if firms share them           | \$0                                                                                                                 |
| 2 · MVP with design partners | Features tagged MVP, for one workflow | Real partner data, in shadow mode                      | Hosting, at tens to low hundreds of dollars a month (rough estimate). A hosted AI model only if a partner allows it |
| 3 · SaaS v1                  | Features tagged v1                    | Paying customers' data                                 | The first big bill: a SOC 2 security report at \$15,000 to \$40,000, plus legal documents                           |
| 4 · Network and scale        | Features tagged Later                 | Many customers' data                                   | Paid from revenue or a seed round                                                                                   |

**One date we do not control.** EU and UK T+1 goes live on 11 October 2027, under a year from today. We will most likely not be selling to small buy-side firms before then. Our working assumption, which the interviews must test, is that firms going live with manual processes will still need help afterwards. If that turns out wrong, drop the buy-side pack rather than rush it.

## Decisions the team must make now

Eight decisions unblock the plan; the first four should be settled before any interview is booked.

- [ ] Rename the product. Pick three candidates and check trademarks and web domains; avoid anything close to eClerx.

- [ ] Agree who is in beyond the course: hours, roles, and a simple written founders' agreement.

- [ ] Check S P Jain's policy on who owns work built for a course. This is not legal advice; ask the school.

- [ ] Confirm with Dr. Guha that the course scope stays the securities version, now with MT5 demo files as a real test.

- [ ] Choose the first segment to interview. Default: regulated FX and CFD brokers.

- [ ] List 15 people to interview and book the first five.

- [ ] Ask the back-office contact to review the list of break types now, before the build.

- [ ] Decide the model policy for the MVP: local models only, or an optional hosted model with no data retention.

## Sources

Opened and read in full:

- [Finance Magnates: Doo Clearing automates reconciliations with Aurum Solutions](https://www.financemagnates.com/forex/doo-clearing-automates-reconciliations-aims-to-save-2-hours-daily/)

- [Track360: forex broker back-office software operator guide, 2026](https://www.track360.io/blog/forex-broker-back-office-software-reporting-operator-guide-2026)

- [Anthropic: Claude API pricing](https://platform.claude.com/docs/en/about-claude/pricing)

- [Swift: one year of US T+1 settlement data](https://www.swift.com/de/node/310326)

- [Deutsche Bank flow: five questions on AI in custody, clearing and fund services](https://flow.db.com/Topics/trust-and-securities-services/five-questions-on-ai-in-custody-clearing-and-fund-services)

- [A-Team Insight: Duco maps a path towards agentic post-trade operations](https://a-teaminsight.com/blog/duco-maps-a-path-towards-agentic-post-trade-operations/)

Used from search results:

- [Xceptor: Confirmations Agent product sheet](https://www.xceptor.com/hubfs/Xceptor%20Confirmations%20Agents.pdf)

- [Compare the Cloud: Duco opens agentic post-trade platform](https://www.comparethecloud.net/news/duco-opens-agentic-post-trade-platform-to-financial-services-as-settlement-windows-shrink/)

- [FinTech Global: Duco launches agentic operations platform](https://fintech.global/2026/05/27/duco-launches-agentic-operations-platform-for-finance/)

- [Financial IT: Duco launch statement](https://financialit.net/news/artificial-intelligence/duco-launches-first-agentic-operations-platform-financial-services)

- [Asset Servicing Times: SmartStream's new Smart Reconciliations Premium, Sept 2026](https://www.assetservicingtimes.com/assetservicesnews/industryarticle.php?article_id=18357)

- [Broadridge: OpsGPT agentic capabilities](https://www.broadridge.com/press-release/2025/broadridge-enhances-opsgpt)

- [Clearstream: settlement dashboard and prediction](https://www.clearstream.com/clearstream-en/securities-services/data-and-digital-solutions/data-solutions/settlement-dashboard-and-prediction)

- [Securities Finance Times: Citi, J.P. Morgan and AccessFintech](https://www.securitiesfinancetimes.com/securitieslendingnews/regulationarticle.php?article_id=225641)

- [Taskize: platform page](https://www.taskize.com/platform)

- [DTCC: ALERT SSI database](https://www.dtcc.com/institutional-trade-processing/itp/alert) and [CTM trade matching platform](https://www.dtcc.com/institutional-trade-processing/itp/ctm)

- [Runtime Wire: Sellara startup spotlight](https://runtimewire.com/article/startup-spotlight-sellara-is-building-ai-agents-for-the-work-after-a-wall-street)

- [Dealroom: FopsAI](https://app.dealroom.co/companies/fopsai)

- [Pulse 2.0: Five Bells seed financing](https://pulse2.com/five-bells-seed-financing-raised-to-expand-digital-asset-post-trade-infrastructure-platform/)

- [Unite.AI: Nomerra raises \$2m](https://www.unite.ai/nomerra-raises-2m-to-prevent-private-markets-next-paperwork-crisis/)

- [eClerx: company site](https://eclerx.com/)

- [The TRADE: smaller asset managers warned on T+1](https://www.thetradenews.com/?p=108721)

- [The TRADE: predictions series 2026 on T+1](https://www.thetradenews.com/?p=102629)

- [Euronext: second EU T+1 readiness survey](https://www.euronext.com/en/news/t1-programme-second-readiness-survey-shows-progress-across-europe-clear-gaps-fill)

- [PwC: EU T+1, from roadmap to execution](https://blogs.pwc.de/en/regulatory/article/253440/eu-t1-from-roadmap-to-execution/)

- [Funds Europe: DTCC on settlement readiness for Europe T+1](https://funds-europe.com/getting-settlement-ready-for-europe-t1/)

- [FCA Handbook: CASS 7.16, internal client money reconciliation](https://handbook.fca.org.uk/handbook/CASS/7/16.html)

- [Finance Magnates: 7.4 million active retail FX and CFD accounts, Q1 2026](https://www.financemagnates.com/forex/analysis/74-million-active-accounts-retail-fxcfd-client-base-hits-new-high-in-q1-2026/)

- [Finance Magnates: Intelligence coverage of 265 brokers](https://www.financemagnates.com/forex/finance-magnates-intelligence-expands-broker-volumes-coverage-to-265-brokers/)

- [FX News Group: platforms brokers use in 2025](https://fxnewsgroup.com/forex-news/platforms/what-platforms-are-brokers-using-in-2025)

- [City AM: eClerx FY26 results](https://www.cityam.com/eclerxs-fy26-revenue-at-inr-4217-4-crore-up-by-22-6-q4-fy26-revenue-at-inr-1135-4-crore-up-by-23-9/)

- [Treasury Today: AutoRek reconciliation survey](https://treasurytoday.com/?p=95464)

- [SiliconANGLE: Stacks raises \$23m](https://siliconangle.com/2026/02/19/agentic-finance-automation-startup-stacks-raises-23m-funding/)

- [FinTech Global: Saris raises \$28.8m](https://fintech.global/2026/06/01/saris-raises-28-8m-to-automate-bank-back-offices/)

- [SiliconANGLE: Basis raises \$100m](https://siliconangle.com/2026/02/24/ai-accounting-startup-basis-secures-100m-1-15b-valuation-firms-adopt-agent-based-workflows/)

- [Stripe: Intercom on per-resolution pricing](https://stripe.com/customers/intercom-pricing)

- [Sacra: Intercom monetises AI per resolution](https://sacra.com/chat/h/ea6794a1-b8c6-4d1b-998d-0f9297e7fd59/)

- [SOC2Auditors: SOC 2 for startups](https://soc2auditors.org/insights/soc-2-compliance-for-startups/)

- [B.D. Emerson: SOC 2 for startups](https://www.bdemerson.com/article/soc-2-for-startups)
