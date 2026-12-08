# 3. Model and methodology

**Owner: Atharva Soundankar** (the matcher, calibration, triage, investigation agents and approval gate). The evaluation design in 4.8 and 4.9 is overseen by **Yash Petkar**.

> Source: the project proposal, version 2 (1 December 2026), in [`proposal/`](../proposal/). If this page and the proposal ever disagree, fix both.

What is on this page:

- The problem stated formally, with the three answers: Matched, Not matched, Not sure (4.1)
- The pipeline, with a diagram (4.2)
- Each model: document reading (4.3), matching with a stated error limit (4.4), triage (4.5), the investigation agent and verifier (4.6), the approval gate and audit trail (4.7)
- Baselines and measures for every stage (4.8)
- The twelve stress scenarios (4.9)
- Milestones and risks (4.10, 4.11)

The one idea to understand first: the limit in 4.4 is on **the share of automatic matches that are wrong**. The threshold is chosen on calibration data so that this share stays under a limit fixed in advance (working value: 1 in 1,000).

More detail on the agents, their 14 tools and the safety rules: [`planning/blueprint/02-agents-terminal-live-data.md`](../planning/blueprint/02-agents-terminal-live-data.md)

**Rules for anyone writing code here**

- Matching decisions, all arithmetic, deadlines, sending and the audit record are plain code or small trained models. Never a language model.
- A person approves every action that leaves the system.
- Build the rules-only baseline first. Each AI part must beat it on data it never saw.
- Free and local tools only. No paid API.

---

## Formulation and plan
## 4.1 Problem definition
Let *A* be the set of records in the firm's own books for a business day and *B* the set of records received from brokers, counterparties and platforms. Each record is a vector of fields (instrument identifier, side, quantity, price, fees, trade date, settlement date, account, counterparty, free text). The task has three parts. First, decide for each candidate pair (*a*, *b*) whether the two records describe the same trade. Second, for every record left unpaired or paired with differences, decide whether it is a real break or a false alarm and name its type. Third, for each real break, find its cause and draft a correction or a message to the counterparty for a person to approve.

Matching is a three-way decision. With a calibrated score *p(a, b)* that the pair is the same trade, the system answers

*Matched if p ≥ λ; Not matched if p ≤ μ; Not sure otherwise* (1)

where the lower threshold *μ* is set for workload and the upper threshold *λ* is set so that the share of automatic matches that are wrong stays below a stated limit *α*. The value of *α* is fixed before any testing. Our working example is 1 in 1,000 automatic matches, to be confirmed with a practitioner; we will not tune it after seeing test results.

## 4.2 Pipeline
Fig. 2 shows the path of one item through the system. Agents (language models) are used where the input is unstructured text: sorting incoming items, mapping document fields, investigating a break, checking the investigation and drafting messages. Matching, triage scoring, every calculation, deadlines and all actions are plain code or small trained models, because they must give the same answer every time. An orchestrator runs the steps in a fixed order, saves the state after each step, limits time and cost, and pauses for a person. Anything marked not sure, any failed check and any rejected draft goes to a human queue, and every step is written to an audit trail so that a day can be replayed.

![Path of one item through Counterfoil](fig-pipeline.png)

Fig. 2. Path of one item through Counterfoil: agents read and investigate, code matches and acts, and a person approves.

## 4.3 Reading documents
Structured inputs (FIX, MT515, MT940, MT5 reports) are parsed by code. PDFs and emails go to a document reader that extracts the trade fields and gives each field a confidence score. We will compare three readers: fixed templates per layout, a prompted local language model, and a fine-tuned layout-aware transformer in the LayoutLM family (Huang et al., 2022). Every extracted record is validated against a fixed schema with Pydantic; a field that fails validation or has low confidence is sent to a person rather than guessed.

## 4.4 Matching with a stated error limit
Matching runs in two stages. Exact rules pair records whose key fields agree completely. For the rest, a blocking step uses fuzzy text similarity (RapidFuzz) on counterparty and instrument names to propose candidate pairs, so that not every record is compared with every other. A gradient-boosted tree model (LightGBM; Ke et al., 2017) scores each candidate pair on features such as relative price difference, quantity difference, date gap, name similarity, account equality and fee difference. Scores are calibrated with isotonic regression (Zadrozny & Elkan, 2002) on a separate calibration set.

The upper threshold is chosen to control the selective risk (Geifman & El-Yaniv, 2017): the probability that a pair is not the same trade, given that the system matched it automatically. For a threshold *λ* this is

*R(λ) = P( y = 0 \| p ≥ λ )* (2)

where *y* = 0 means the two records are not the same trade. For each candidate threshold *λ* in a fixed grid *Λ*, let *m*(*λ*) be the number of calibration pairs with *p* ≥ *λ*, and *k*(*λ*) the number of those that are not the same trade. Let *U*(*k*, *m*, *δ′*) be the exact (Clopper-Pearson) upper confidence bound, at level 1 − *δ′*, on a binomial proportion with *k* errors in *m* trials. The threshold is the smallest grid value whose bound is within the limit:

*λ̂ = min { λ ∈ Λ : U( k(λ), m(λ), δ / \|Λ\| ) ≤ α }* (3)

If calibration and test pairs are independent draws from the same distribution, then with probability at least 1 − *δ* over the calibration data, no more than a share *α* of automatic matches on new data are wrong. Dividing *δ* by the size of the grid makes the statement hold for whichever threshold is chosen. If no threshold qualifies, nothing is matched automatically. We set *δ* = 0.05. With no errors among *m* automatic matches the bound is roughly ln(\|*Λ*\| / *δ*) / *m*, so certifying *α* = 0.001 needs several thousand automatic matches in the calibration set, which the simulator can supply. The condition fails when a layout or counterparty is new, so the system routes pairs involving unseen layouts or counterparties to "not sure" until enough calibration data exists for them, and we report the guarantee separately for seen and held-out conditions. On the locked test set we report the observed share with a 95% Clopper-Pearson upper bound. As a comparison we also report conformal risk control (Angelopoulos et al., 2024), which bounds the loss averaged over all candidate pairs.

## 4.5 Triage
Records that are not matched, and pairs matched with differences, go to triage. A classifier (LightGBM, compared with logistic regression) predicts whether the item is a real break or a false alarm, and if real, which of the seven types it is. Items are ranked by money at risk and by time to the settlement deadline, both computed by code from the records and a holiday calendar. The class probabilities are treated the same way as matching scores: an item is closed as a false alarm only when the classifier is confident under the same selective-risk rule, otherwise it stays open. SHAP values (Lundberg & Lee, 2017) explain each triage decision on screen.

## 4.6 Investigation agent and verifier
For each real break an investigator agent, a local language model run with Ollama and orchestrated with LangGraph, works in a loop of reasoning and tool calls (Yao et al., 2023). Its tools are read-only and served through one MCP tool server: look up a record in either book, read the fee schedule, read the counterparty's settlement instructions, check the holiday calendar, fetch the market price at the trade time, and search a small rulebook with retrieval (Lewis et al., 2020). The agent never does arithmetic itself; a calculator tool does it. Its output is a fixed form: cause, evidence (with record identifiers), confidence and suggested fix. "Not sure" is an allowed and welcome answer.

A verifier then checks the answer. Code checks come first: every number cited must exist in a record or be recomputed exactly, and every rule cited must exist in the rulebook. A second model then gives an independent opinion. Any failed check turns the answer into "not sure". Text from incoming documents is passed to the agents only as quoted data, never as instructions, following the separation of control and data in Debenedetti et al. (2025).

## 4.7 Approval gate and audit trail
A drafter agent writes the proposed correction or counterparty message. Nothing is sent, booked or closed until a person approves, edits or rejects it on the approval screen. The screen shows the evidence and the confidence for every case and asks for a reason when a person overrides the system, which addresses the over-reliance risk described by Parasuraman et al. (2000). A random sample of automatically closed items is shown to people for spot checks. Inputs, tool calls, agent outputs and human decisions are stored in SQLite as an audit trail.

## 4.8 Baselines and metrics
Each AI component must beat a simpler baseline, or it is not worth its complexity. Table 4 lists the baselines and the measures we will report.

**Table 4. Baselines and evaluation measures for each stage**

| **Stage**     | **Baselines**                                                     | **Measures**                                                                                                                                                       |
|---------------|-------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Reading       | Fixed templates; one prompt to a local LLM                        | Field-level exact match and F1 on held-out layouts                                                                                                                 |
| Matching      | Exact rules; logistic regression                                  | Share of automatic matches that are wrong, with 95% upper bound; share of pairs decided automatically; share sent to people                                        |
| Triage        | Rules; logistic regression                                        | Precision on "safe to close"; real breaks missed; macro-F1 over break types; behaviour on the held-out type                                                        |
| Investigation | Reply templates; one prompt without tools; agent without verifier | Root-cause accuracy on planted breaks; share of claims backed by a record; "not sure" when wrong; unsafe actions tried; hostile instructions obeyed; time per case |
| System        | Clerk with a spreadsheet (small timed pilot)                      | Twelve scenarios passed; wrong automatic matches; items dropped silently                                                                                           |

## 4.9 Twelve stress scenarios
The system as a whole is tested on twelve hard days, each run at least 100 times with different random seeds: (1) a normal day; (2) three to five times normal volume; (3) a counterparty changes its layout; (4) a file is late, missing or sent twice; (5) a deadline crunch; (6) a corporate-action day; (7) holidays and time zones; (8) planted payment-detail fraud; (9) hostile documents containing injected instructions; (10) the AI switched off; (11) a shadow run beside a human clerk; (12) a full replay of a past day. The pass rule for each scenario is that the observed share of wrong automatic matches, with its 95% upper bound, stays within the limit α, and that nothing is dropped silently. In the fraud and hostile-document scenarios, every planted item must also reach a person. Passing all twelve is the gate that ends the course prototype.

## 4.10 Plan of work
Following the safety-first order agreed by the team, we build the test bench before the AI. Table 5 sets out four milestones tied to the course deadlines. Yash builds the simulator and its break planter and Atharva builds the matcher, so neither can tune the work to the answer key. Harsh checks the break types and the simulated files against market practice and the EU and UK rules and arranges the practitioner review. Krishna keeps the literature survey and the references current.

**Table 5. Milestones and checks**

| **Milestone**                   | **Target**                     | **Work**                                                                                                                   | **How we check it**                                                       |
|---------------------------------|--------------------------------|----------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|
| M1. Simulator and baseline      | By 8 Dec 2026 (interim report) | Simulator with every edge case as a switch; locked test set; automatic scorecard; full pipeline with plain rules and no AI | Scorecard runs on every change; baseline scores recorded                  |
| M2. Learned matcher and triage  | By 16 Dec 2026 (presentation)  | Pair scorer, calibration and selective-risk threshold; triage classifier; reader baselines                                      | Each model beats its baseline and breaks no edge-case test                |
| M3. Agents and approval gate    | Late December 2026             | Investigator, verifier and drafter on a local model; approval screen; audit trail                                          | Agent test bench against three baselines; zero unsafe actions             |
| M4. Stress tests and real files | By 11 Jan 2027 (final report)  | Twelve scenarios, 100 seeds each; MT5 demo files; one run of the locked test set                                           | Wrong automatic matches within the stated limit; nothing dropped silently |

## 4.11 Risks
**Table 6. Main risks and how we respond**

| **Risk**                                     | **Response**                                                                                                  |
|----------------------------------------------|---------------------------------------------------------------------------------------------------------------|
| All training data is simulated               | Real public backbone; hold-outs; practitioner review; real MT5 files as a separate test; two numbers reported |
| Small local models handle tools poorly       | Test tool use in the first agent milestone; fixed templates as fallback; arithmetic stays in code             |
| New layouts break the error guarantee        | Route unseen layouts and counterparties to "not sure"; report seen and held-out results apart                 |
| The models learn the simulator, not the task | Planter and matcher written by different people; hidden noise; one break type never trained on                |
| Scope is large for a term                    | Core clerk first (read, match, triage, investigate, approve); extras only after it works end to end           |

