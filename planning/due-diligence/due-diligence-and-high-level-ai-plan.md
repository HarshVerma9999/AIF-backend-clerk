# E-Clerk: Real-World Due Diligence and High-Level AI Plan

Nov 24, 2026 · @Harsh

## Summary

The evidence confirms the problem is real, costly and growing, and it changes where the AI should focus. The biggest manual burden in post-trade is not matching itself but **handling exceptions**: sorting real problems from false alarms, investigating them and chasing counterparties by email. Industry is moving exactly there with agentic AI, but adoption is still early, so this is a strong space for a high-level AI project.

What the research shows:

- **Cost:** EU firms pay about €70 million a month in penalties for late matching and failed settlement, and the EU and UK move to one-day settlement (T+1) on 11 October 2027.

- **Still manual:** after the US move to T+1, about half of post-trade exceptions were still resolved by email or phone. UK regulators found data still moving by email, PDF, Excel and even paper.

- **Why trades fail:** lack of securities is the top cause, followed by late or failed matching from wrong settlement instructions (SSIs), missing counterparty data and data mismatches.

- **Where AI is going:** 80% of post-trade firms use generative AI somewhere, but only 11% run agentic AI in production. Vendors report large time savings from AI agents on break investigation.

**Recommendation:** upgrade E-Clerk from a matching tool to an **agentic exception-management system** with six AI components:

1.  a document AI Reader

2.  a calibrated matcher with a statistical guarantee

3.  an exception triage model

4.  an investigator agent with tools and rulebook search

5.  an SSI risk and fraud monitor

6.  a settlement-fail forecaster

A person approves every action. Sections 4 to 6 give the detail, the architecture and how we prove each part.

## The problem in the real world

Regulators, market infrastructures, surveys and practitioners all describe the same picture: settlement deadlines are shrinking while much of the checking and chasing is still manual.

| Evidence                                                                                                                                                               | What it shows                                           | Source                                                                                                                                                                                                                                                                                                                        |
|------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| EU penalties average about €70.43m a month for late matching and settlement fails                                                                                      | Fails have a direct, measurable cost                    | [DTCC, citing ECB T2S Annual Report 2023](https://www.dtcc.com/dtcc-connection/articles/2025/september/16/cracking-the-european-t1-code-for-apac-firms)                                                                                                                                                                       |
| EU and UK move to T+1 on 11 October 2027                                                                                                                               | Half the time to find and fix errors                    | [Euroclear](https://www.euroclear.com/campaigns/en/t1.html)                                                                                                                                                                                                                                                                   |
| 5.2% of instructions failed at Clearstream in 2025, its lowest since 2022                                                                                              | Fails are still common, even at a top depository        | [Clearstream CSDR fails report 2025](https://www.clearstream.com/caas/v1/media/4269612/data/bd0fdd0fe06bacf1ae2c170a86bf573c/cbl-sett-rep.pdf)                                                                                                                                                                                |
| ESMA proposes same-day allocations and machine-readable confirmations, plus more detailed reporting of fail reasons                                                    | Regulators are pushing paper and PDF out of the process | [Finance Magnates on ESMA final report, Oct 2025](https://www.financemagnates.com/forex/eu-moves-closer-to-t1-as-esma-finalizes-settlement-rules-retail-traders-could-gain)                                                                                                                                                   |
| UK taskforce found data still sent by email, PDF, Excel or paper; requires electronic confirmation by 23:59 on trade date and a standard for sharing SSIs, by end-2026 | Unstructured documents are a recognised blocker         | [UK Accelerated Settlement Taskforce](https://assets.publishing.service.gov.uk/media/6603f31bc34a860011be762c/Accelerated_Settlement_Taskforce_Report.pdf), [Technical Group, Feb 2025](https://assets.publishing.service.gov.uk/media/67a4974aa9f973ede06b3c1c/Accelerated_Settlement_Technical_Group_report_-_Feb_2025.pdf) |
| US T+1: affirmation rose from 73% (Jan 2024) to about 95% by the deadline; fail rates stayed around 2–3%                                                               | Automation works, but fails do not disappear            | [ICI](https://www.ici.org/news-release/24-t1-after-action-report-release), [SIFMA](https://www.sifma.org/news/press-releases/sifma-ici-and-dtcc-release-t1-after-action-report-industry-coordination-led-to-successful-transition-reducing-risk-and-costs-in-the-system)                                                      |
| 51% of post-T+1 exceptions still resolved manually by email or phone; European parties settling into North America saw late settlement rise 5%                         | Exception handling is the manual bottleneck             | [Swift, one year of T+1](https://www.swift.com/de/node/310326)                                                                                                                                                                                                                                                                |
| Reconciliation volumes growing more than 25% a year                                                                                                                    | Manual teams cannot scale with volume                   | [Asset Servicing Times, June 2026](https://smart.stream/wp-content/uploads/smartstream-resources/2026-06-19-ASTimes-issue-392-Reconciliations.pdf)                                                                                                                                                                            |
| 84% of UK and US payment firms rely heavily on manual tasks and spreadsheets for reconciliation                                                                        | Spreadsheets remain the default tool                    | [Treasury Today, AutoRek survey](https://treasurytoday.com/?p=95464)                                                                                                                                                                                                                                                          |
| Ops staff on Reddit describe bank operations jobs as “manual data work” and “repetitive”; job ads still ask analysts to maintain Excel reconciliation files            | Practitioners feel the pain directly                    | [eFinancialCareers](https://www.efinancialcareers.co.uk/news/2021/11/operations-jobs-banking-boring), [job ad](https://www.serendipath.com/jobs/trade-support-analyst-at-confidential-3223)                                                                                                                                   |
| About 10% of daily FX settlement (\$1.4tn) still settles without risk protection                                                                                       | FX carries its own settlement risk                      | [BIS Quarterly Review, June 2026](https://www.bis.org/publ/qtrpdf/r_qt2606c.htm), [e-Forex](https://e-forex.net/?p=14129)                                                                                                                                                                                                     |

**How the industry is applying AI today:**

- **Adoption:** a September 2026 survey of 205 post-trade firms found 80% use generative AI somewhere, but only 11% run agentic AI in production (38% piloting). Reconciliations and trade matching show the strongest planned adoption. Data privacy and lack of expertise are the top barriers ([Deutsche Bank flow, citing ValueExchange/ISSA](https://flow.db.com/Topics/trust-and-securities-services/five-questions-on-ai-in-custody-clearing-and-fund-services)).

- **Agents on exceptions:** Duco reports an average 76% cut in manual reconciliation time across 12 institutions in production trials, including over 73% on break investigation. Its agents triage exceptions, propose root causes and suggest rules that humans approve ([A-Team Insight](https://a-teaminsight.com/blog/duco-maps-a-path-towards-agentic-post-trade-operations/)). These are vendor-reported figures.

- **Fail prediction:** Deutsche Bank's S2 Predict gives clients early warning of settlement risk, live in the Netherlands.

- **Document AI:** S&P Global uses LLMs to extract corporate-action data from unstructured announcements ([S&P Global](https://www.spglobal.com/market-intelligence/en/news-insights/research/2025/11/unlocking-efficiency-in-corporate-actions-data-management-with-automated-document-extraction)). Swift, Euroclear, DTCC and other institutions are testing LLMs plus blockchain for the same problem ([Blockworks](https://blockworks.com/news/chainlink-industry-initiative)).

## Root causes

The top cause of failed trades is missing securities, but most of the *manual work* comes from instruction errors, bad reference data and false alarms. E-Clerk can attack five of the seven causes below directly, and can only warn early on the first one.

| Rank | Cause                                | What happens                                                                                                                      | Evidence                                                                                                                                                                                                    | Can E-Clerk help?                                      |
|------|--------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------|
| 1    | Lack of securities                   | The seller cannot deliver in time                                                                                                 | Main cause at European CSDs ([ECSDA](https://ecsda.eu/wp-content/uploads/2023/11/2023_11_ECSDA_Settlement_report.pdf)); 70% of repo fails ([Swift, citing ERCC](https://www.swift.com/zh-hans/node/308502)) | Partly: predict the fail early, it cannot create stock |
| 2    | Late matching and instruction errors | Wrong SSIs, missing counterparty data, corrections needed                                                                         | [ECSDA](https://ecsda.eu/wp-content/uploads/2023/11/2023_11_ECSDA_Settlement_report.pdf)                                                                                                                    | Yes: read, match and flag before the deadline          |
| 3    | Account and data mismatches          | Top three reasons for unmatched instructions: wrong safekeeping account or agent, trade data mismatch, settlement amount mismatch | [Swift](https://www.swift.com/de/node/310326)                                                                                                                                                               | Yes: the core matching and diagnosis job               |
| 4    | Unstructured, manual flows           | Email, PDF, Excel and paper; exceptions chased by phone                                                                           | [UK taskforce](https://assets.publishing.service.gov.uk/media/6603f31bc34a860011be762c/Accelerated_Settlement_Taskforce_Report.pdf), [Swift](https://www.swift.com/de/node/310326)                          | Yes: document AI and an investigator agent             |
| 5    | False breaks                         | Timing differences and reference-data gaps look like errors but are not                                                           | [A-Team Insight on Duco](https://a-teaminsight.com/blog/duco-maps-a-path-towards-agentic-post-trade-operations/)                                                                                            | Yes: triage false from real breaks                     |
| 6    | Time zones and volume spikes         | Cut-offs missed; volatility floods operations                                                                                     | [Swift](https://www.swift.com/de/node/310326), [Deutsche Bank](https://flow.db.com/securities-services/breaking-the-settlement-failure-chain)                                                               | Partly: prioritise by deadline and risk                |
| 7    | Lack of cash                         | Buyer cannot pay                                                                                                                  | Much less frequent than lack of securities ([ECSDA](https://ecsda.eu/wp-content/uploads/2023/11/2023_11_ECSDA_Settlement_report.pdf))                                                                       | Out of scope                                           |

**One extra risk to note:** Swift warns that checking confirmations and statements is a key defence against fraud in back offices, and that free-format messages should not be used to change payment instructions ([Swift information paper](https://swift.com/swift_resource/51116)). A changed SSI is therefore both an error source and a fraud signal.

## Where AI solves it

Each real pain point gets an AI component with a number we can measure. Priority says what we build first; if time runs short we cut from the bottom.

| \#  | Real-world pain                                         | AI component                              | Technique (all free, local)                                                                                                                                     | How we measure it                                                                    | Priority |
|-----|---------------------------------------------------------|-------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------|----------|
| 1   | Confirmations and SSIs arrive as email, PDF and scans   | **Document AI Reader**                    | Fine-tuned layout-aware transformer; OCR for scans; schema checks on every field                                                                                | Field accuracy on broker layouts held out from training, vs rules and a prompted LLM | Must     |
| 2   | Matching must never hide a real problem                 | **Calibrated Matcher**                    | LightGBM pair scorer, calibration, conformal prediction for a stated error limit                                                                                | False-match rate against the target; share sent to people                            | Must     |
| 3   | Thousands of exceptions, many of them false breaks      | **Exception triage**                      | Classifier separating timing and reference-data noise from real breaks, ranked by money and deadline                                                            | Precision on “safe to close”; real breaks missed                                     | Must     |
| 4   | Half of exceptions still chased by email and phone      | **Investigator agent**                    | Local LLM agent with tools (ledger lookup, SSI and fee checks, holiday calendar, exact arithmetic in code) and RAG over rulebooks; drafts counterparty messages | Correct root cause on planted breaks; time saved in the clerk test                   | Must     |
| 5   | Wrong SSIs are a top matching failure and a fraud route | **SSI risk monitor**                      | Anomaly detection on SSI changes plus a graph of counterparties and accounts, e.g. a new account set by email two days before a large payment                   | Detection rate on planted errors and fraud; false alarms per day                     | Should   |
| 6   | Lack of securities causes most fails, found too late    | **Fail forecaster**                       | Gradient boosting vs a neural net on trade, counterparty and inventory features; time-to-settle model                                                           | Early-warning lead time; precision of top-risk list                                  | Should   |
| 7   | Recurring breaks are fixed by hand every day            | **Rule-proposal agent**                   | Pattern mining over resolved breaks; proposes a plain rule that a human approves                                                                                | Share of recurring breaks covered by approved rules                                  | Could    |
| 8   | Corporate-action notices are unstructured               | **Corporate-actions extractor** (stretch) | LLM extraction into a fixed structure, checked against the source text                                                                                          | Field accuracy on sample notices                                                     | Could    |

Across all of them, **every correction a person makes is saved**, and active learning sends the model's least-sure cases to people first, so it improves with fewer labels.

## Recommended architecture

<img src="./images-due-diligence-and-high-level-ai-plan/media/image1.png" style="width:6in;height:4.32143in" alt="E-Clerk architecture · 4 core steps, 2 monitors, human approval" />

E-Clerk architecture · 4 core steps, 2 monitors, human approval

Documents and records flow through the four core steps (our assigned topic). The two monitors watch for risky SSI changes and likely fails. Everything ends in a human approval queue, and every correction flows back to retrain the models.

## What makes it high-level AI, and how we prove it

It is high-level because it combines six AI families in one working system, each measured against a simpler baseline, with controls a bank would expect.

**The six AI families:**

- **Document AI:** layout-aware transformers that read real-looking PDFs and emails.

- **Trustworthy machine learning:** calibrated probabilities plus conformal prediction, so error rates are stated, not hoped for.

- **Agentic AI:** an LLM that plans, calls tools and cites the rules it used.

- **Retrieval (RAG):** answers grounded in rulebooks and fee schedules.

- **Anomaly and graph analytics:** spotting suspicious SSI changes and unusual trades.

- **Forecasting and learning from people:** fail prediction, plus active learning from human corrections.

**How we prove it:**

- Every model is compared with a simple baseline (rules, or a prompted LLM).

- Tests use broker layouts and counterparties held out from training, and a locked test set evaluated once.

- The investigator agent is scored on planted breaks where we know the true cause.

- A timed clerk test compares Excel with E-Clerk, reported as a small pilot.

- A back-office professional reviews how realistic the simulator is.

**Responsible-AI controls:**

- **Human approval:** the AI never approves, books or sends anything.

- **No AI arithmetic:** all numbers come from plain code, never from the LLM.

- **Full audit trail:** inputs, the agent's reasoning, tool calls and the human decision are saved.

- **Local models:** data never leaves the machine, which answers the top adoption barrier in the industry survey (data privacy).

- **Guarding against “approve, approve, approve”:** Duco's CEO warns about this automation bias. We show confidence and evidence on every case, require a reason to override, and spot-check a random sample of auto-closed items.

- **Regulatory fit:** the UK FCA says it relies on existing accountability and governance rules for AI rather than AI-specific regulation ([A-Team Insight](https://a-teaminsight.com/?p=80437)), so our controls follow that governance approach.

## Risks and what we must not claim

The biggest risk is scope: eight components is a lot for a student team, so the Must rows come first and the rest are cut if time runs short.

| Risk                                                           | What we do about it                                                                                                         |
|----------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------|
| All data is synthetic                                          | Say so on every result; hold out layouts and counterparties; get the simulator reviewed by a practitioner                   |
| The top fail cause (lack of securities) is outside our control | Claim early warning only, never “prevents fails”                                                                            |
| Fail prediction may just learn the simulator's own rules       | Hidden causes and noise in the simulator; test under changed conditions; frame it as a working pipeline ready for real data |
| Small local LLMs make mistakes with tools                      | Test tool use in the first milestone; keep templates as a fallback; arithmetic stays in code                                |
| Industry numbers come from vendors                             | Label Duco's 76% and similar figures as vendor-reported                                                                     |
| Scope creep                                                    | Must, Should, Could tiers; the core e-clerk must work end to end before any extra                                           |

**Do not claim:** real-world accuracy, money saved for a real bank, regulatory approval, or that the AI acts on its own. **Do claim:** a working, tested prototype on realistic data, with measured results against baselines.

## Sources

Opened and read in full for this research:

- [Swift: one year of US T+1 settlement data](https://www.swift.com/de/node/310326)

- [ECSDA: settlement efficiency report, Nov 2023](https://ecsda.eu/wp-content/uploads/2023/11/2023_11_ECSDA_Settlement_report.pdf)

- [Deutsche Bank flow: five questions on AI in custody, clearing and fund services, Nov 2026](https://flow.db.com/Topics/trust-and-securities-services/five-questions-on-ai-in-custody-clearing-and-fund-services)

- [A-Team Insight: Duco maps a path towards agentic post-trade operations](https://a-teaminsight.com/blog/duco-maps-a-path-towards-agentic-post-trade-operations/)

Used from search results (official and industry pages):

- [DTCC: Cracking the European T+1 code (ECB penalty figure)](https://www.dtcc.com/dtcc-connection/articles/2025/september/16/cracking-the-european-t1-code-for-apac-firms)

- [Euroclear: T+1 in Europe](https://www.euroclear.com/campaigns/en/t1.html)

- [Clearstream: CSDR settlement fails report 2025](https://www.clearstream.com/caas/v1/media/4269612/data/bd0fdd0fe06bacf1ae2c170a86bf573c/cbl-sett-rep.pdf)

- [Finance Magnates: ESMA final report on settlement discipline, Oct 2025](https://www.financemagnates.com/forex/eu-moves-closer-to-t1-as-esma-finalizes-settlement-rules-retail-traders-could-gain)

- [UK Accelerated Settlement Taskforce report](https://assets.publishing.service.gov.uk/media/6603f31bc34a860011be762c/Accelerated_Settlement_Taskforce_Report.pdf)

- [UK Accelerated Settlement Technical Group report, Feb 2025](https://assets.publishing.service.gov.uk/media/67a4974aa9f973ede06b3c1c/Accelerated_Settlement_Technical_Group_report_-_Feb_2025.pdf)

- [ICI: T+1 After Action Report release](https://www.ici.org/news-release/24-t1-after-action-report-release)

- [SIFMA: T+1 After Action Report](https://www.sifma.org/news/press-releases/sifma-ici-and-dtcc-release-t1-after-action-report-industry-coordination-led-to-successful-transition-reducing-risk-and-costs-in-the-system)

- [Asset Servicing Times, issue 392: reconciliations, June 2026](https://smart.stream/wp-content/uploads/smartstream-resources/2026-06-19-ASTimes-issue-392-Reconciliations.pdf)

- [Treasury Today: AutoRek reconciliation survey](https://treasurytoday.com/?p=95464)

- [eFinancialCareers: what Reddit users say about bank operations jobs](https://www.efinancialcareers.co.uk/news/2021/11/operations-jobs-banking-boring)

- [Trade support analyst job advertisement](https://www.serendipath.com/jobs/trade-support-analyst-at-confidential-3223)

- [BIS Quarterly Review: FX settlement risk, June 2026](https://www.bis.org/publ/qtrpdf/r_qt2606c.htm)

- [e-Forex: FX settlement risk from the BIS 2025 survey](https://e-forex.net/?p=14129)

- [Swift: settlement fails, getting to the root of the problem](https://www.swift.com/zh-hans/node/308502)

- [Swift: mitigating fraud risk through strengthened payment operations](https://swift.com/swift_resource/51116)

- [Deutsche Bank flow: breaking the settlement failure chain](https://flow.db.com/securities-services/breaking-the-settlement-failure-chain)

- [S&P Global: automated document extraction for corporate actions](https://www.spglobal.com/market-intelligence/en/news-insights/research/2025/11/unlocking-efficiency-in-corporate-actions-data-management-with-automated-document-extraction)

- [Blockworks: Chainlink corporate actions initiative](https://blockworks.com/news/chainlink-industry-initiative)

- [A-Team Insight: Duco Agentic Workspace results and FCA stance](https://a-teaminsight.com/?p=80437)
