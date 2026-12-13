# Literature survey

## 2.1 Scope and method

This survey asks one question: what does prior work offer, and what does it leave open, for an AI clerk that reconciles trades with a stated limit on wrong automatic matches? It follows the design of the system, from the business problem to the evaluation, in eight strands. Each strand ends with what the project takes from it and what it leaves open.

**Sources.** The survey draws on about sixty sources: peer-reviewed papers in statistics, machine learning, databases and information systems; central-bank working papers; EU regulation; and industry reports. Every reference was checked against its DOI record, publisher page, proceedings, arXiv or official page on 9 December 2026, and the claims that carry numbers were checked again on 12 December 2026. Where a source could be read only in part, the text says so.

**Grading of evidence.** The three kinds of source carry different weight, and the text keeps them apart:

- **Peer-reviewed research** (journals, NeurIPS, ICML, ICLR, VLDB, SIGMOD, KDD): the strongest; cited for claims.
- **Official and central-bank sources** (EU regulation, ESMA, the Bank of England, the Federal Reserve Bank of New York): strong for facts and rules.
- **Practice sources** (industry associations, vendors, theses, patents and trade press): useful for how the work is done today. Their figures are reported as claims, not findings.

## 2.2 Settlement fails and the move to T+1

Many settlement fails come from avoidable data and instruction errors, and a shorter settlement cycle leaves less time to catch them. Fleming and Garbade (2005) used Federal Reserve data from July 1990 to December 2004 and showed that fails in US Treasuries are frequent, that they rise when borrowing a security costs about as much as failing to deliver it, and that some come from plain miscommunication between buyer and seller. Gurrola-Perez et al. (2019) modelled UK settlement fails as a network in which one failed delivery causes the next, and studied how buy-ins can break these chains.

Practice sources describe the causes seen day to day. ECSDA (2023), the association of European central securities depositories, ranks lack of securities first among the causes of fails, followed by instructions put on hold and late or missing matching. Swift (n.d.) names wrong safekeeping accounts, trade-data mismatches and settlement-amount mismatches as the top reasons instructions stay unmatched, and quotes a ValueExchange study in which 51% of exceptions after the US move to T+1 were still resolved by hand.

Regulation sets the deadline. The Central Securities Depositories Regulation (Regulation (EU) No 909/2014) introduced cash penalties for fails, with the detailed rules in Commission Delegated Regulation (EU) 2018/1229, now amended by Commission Delegated Regulation (EU) 2026/1536. The US moved to T+1 in May 2024. Its after-action report records affirmation on trade date rising from 73% at the end of January 2024 to about 95%, while fail rates stayed close to their old level (SIFMA et al., 2024). The EU will switch to T+1 on 11 October 2027 (ESMA, 2026), and the UK and Switzerland have announced the same date (CSSF, 2025). The UK taskforce asks for electronic confirmation on trade date and a shared standard for standing settlement instructions (Accelerated Settlement Taskforce, 2024). Depositories and market infrastructures publish preparation guidance for the European move (Euroclear, n.d.; Wotton, 2025).

**What the project takes:** the fail itself is often outside a back office's control, but late matching and instruction errors are not. That is where the clerk acts. **What it leaves open:** the economics papers explain fails at market level and say little about the clerk's daily matching work. The US evidence also cuts both ways: faster affirmation did not lower fail rates. So the project does not promise fewer fails, only faster and safer handling of breaks.

## 2.3 From rules and RPA to governed AI in operations

Automation in operations has moved from rules engines to robotic process automation (RPA), in which software robots repeat a clerk's clicks, and now to AI under human control. Lacity and Willcocks (2016) documented large savings from RPA at Telefónica O2 on stable, rule-bound tasks. Van der Aalst et al. (2018) named its limit: a robot copies a process without understanding it, so it breaks when the input changes shape. Arner et al. (2017) placed this automation inside the growth of RegTech, where compliance becomes a data problem. Cao (2022) surveys AI across finance and notes that operations and post-trade receive far less research attention than trading or credit. Closest to this project, Nizamov (2026) proposes a dual-layer model for central securities depositories: deterministic rules for routine cases and a controlled AI layer for exceptions, under human oversight.

Practice sources show the same direction in industry. A reconciliation vendor describes plans for agentic post-trade operations (A-Team Insight, n.d.), and Deutsche Bank (2026) discusses where AI is entering custody, clearing and fund services, quoting a ValueExchange and ISSA survey of 205 firms from September 2026. These are descriptions of practice, not measured results.

**What the project takes:** the split of plain rules for the routine and governed AI for the rest, with a person approving every action that leaves the system. **What it leaves open:** Nizamov's model is a framework in a practitioner journal and is not tested on data, and Lacity and Willcocks report a single case. The strand supports the design idea but offers no measured benchmark to beat.

## 2.4 Record linkage and entity matching

Matching two records of one trade is a case of record linkage, a field with a fifty-year theory. Fellegi and Sunter (1969) score each candidate pair and use two thresholds that split pairs into links, non-links and a middle band for clerical review. The project's three answers, Matched, Not matched and Not sure, are a modern form of that middle band. Christen (2012) describes the standard pipeline of blocking, comparison and classification, and Konda et al. (2016) built Magellan to make it practical. Deep learning moved the field to learned representations (Mudgal et al., 2018; Barlaug & Gulla, 2021), pre-trained language models lead current benchmarks (Li et al., 2020), and large language models can match records with few or no examples (Narayan et al., 2022; Peeters et al., 2025).

**What the project takes:** blocking first, then a pair scorer, then a review band for a person. **What it leaves open:** this literature optimises precision, recall and F1, and sets the review band by hand. None of it promises a maximum rate of wrong matches, which is what a back office needs. Its benchmarks are product and citation records, where an error is cheap; a wrong trade match hides a real break.

## 2.5 Selective prediction, calibration and conformal methods

This strand supplies the mathematics for the stated limit, which is the heart of the primary research question (RQ2). Chow (1970) first framed the trade-off between making errors and declining to answer. Geifman and El-Yaniv (2017) brought selective classification to deep networks and showed how to choose a rejection threshold with a guaranteed risk. A threshold means something only if the scores are calibrated: Zadrozny and Elkan (2002) introduced isotonic calibration, and Guo et al. (2017) showed that modern neural networks are often over-confident. Conformal prediction gives guarantees that hold for any model, provided the calibration data and the new data are exchangeable (Vovk et al., 2005; Angelopoulos & Bates, 2023), and Bates et al. (2021) and Angelopoulos et al. (2024) extended it to control any bounded loss. Tibshirani et al. (2019) and Barber et al. (2023) show how these guarantees weaken when the data shift. An exact bound on an error rate from a count of errors goes back to Clopper and Pearson (1934).

**Why selective risk and not conformal risk control.** Conformal risk control bounds a loss averaged over all candidate pairs, and most candidate pairs are obvious non-matches. Take 10,000 candidate pairs, of which the system matches 100 automatically and 5 of those are wrong. Averaged over all pairs the error is 5 in 10,000, or 0.05%, which looks safe. Among the matches the system made by itself it is 5 in 100, or 5%. A back office cares about the second number, so the project bounds the error rate among accepted matches: the selective risk of Geifman and El-Yaniv (2017).

Jin et al. (2026) applied calibrated confidence and a final conformal risk-control step to field extraction from financial documents. At a target error below 10%, the baseline confidence signals they tested could clear only 0.1% to 7.0% of fields under risk control, while their full method auto-approved 49% to 72% of fields and held the error within the target. This is an arXiv preprint, not yet peer-reviewed, and the full text was read only in part. The project's scorer is gradient-boosted trees (Ke et al., 2017), and its reasons are explained with SHAP values (Lundberg & Lee, 2017).

**What the project takes:** isotonic calibration, then a threshold chosen with an exact Clopper-Pearson upper bound on the share of wrong automatic matches, corrected for the number of thresholds tried. **What it leaves open:** two limits remain. First, the guarantee needs several thousand calibration matches per condition, which only the simulator can supply, so the guarantee is formally about simulated data. Second, a new counterparty or layout breaks exchangeability. Sending those cases to Not sure is safe but may send much of a real day to people. Jin et al. show the method working on documents; it has not yet been applied to trade matching.

## 2.6 Document AI for financial paperwork

Confirmations arrive as PDFs, scans and emails in many layouts. Layout-aware transformers read text together with its position on the page (Xu et al., 2020; Huang et al., 2022), and OCR-free models read the image directly (Kim et al., 2022). Two public benchmarks allow tests on layouts held out from training. DocILE has about 6,700 annotated business documents, 100,000 synthetic ones and nearly a million unlabelled ones, and its test set includes zero-shot and few-shot layouts (Šimsa et al., 2023). FATURA has 10,000 invoices generated from 50 templates (Limam et al., 2023).

**What the project takes:** field-level confidence, and the habit of testing on layouts the model never saw. **What it leaves open:** no public dataset contains trade confirmations, so these benchmarks are yardsticks only. Reading documents is also the most crowded area commercially and the least novel part of the project. In the final two days it was cut to a note: only the fixed-template reader's round-trip check is reported, and no document model was trained.

## 2.7 Language-model agents, retrieval and safety

Agents that alternate reasoning with tool calls (Yao et al., 2023) and models that learn when to call a tool (Schick et al., 2023) make automated investigation possible. Retrieval-augmented generation grounds answers in a document store (Lewis et al., 2020), which here holds rulebooks, fee schedules and settlement instructions. Wang et al. (2024) survey agent designs more broadly. Two risks matter in a back office. The first is prompt injection: text inside a document can instruct the model to do something else (Greshake et al., 2023), and Debenedetti et al. (2025) defend against it by keeping trusted control flow apart from untrusted data. The second is over-reliance: people stop checking a system that is usually right (Parasuraman et al., 2000), so an interface must show when and why the system is unsure (Amershi et al., 2019).

**What the project takes:** read-only tools, all arithmetic done by code, documents passed to the model as quoted data, an approval gate in front of every action that leaves the system, and a review screen that shows each Not sure case with its differing fields marked. **What it leaves open:** most agent results come from large hosted models, while the project may use only small local models, which call tools less reliably. The investigation question (RQ4) is a stretch goal in the final plan, and the report says so if it was not reached.

## 2.8 Synthetic data and honest evaluation

Real trade breaks are confidential, so the project depends on simulation, and this strand sets the rules for doing it honestly. Assefa et al. (2020) set out the uses and pitfalls of synthetic data in finance. PaySim (Lopez-Rojas et al., 2016) and the anti-money-laundering simulator of Altman et al. (2023) show that a simulator with an answer key can support serious evaluation if its assumptions are stated. Patki et al. (2016) generate synthetic relational data that keeps the structure of real data. Kapoor and Narayanan (2023) catalogue the forms of leakage that inflate machine-learning results.

**What the project takes:** a simulator built on real public facts; hold-out layouts, counterparties and one break type; the break planter and the matcher written by different people; a locked test set scored once; and results on simulated data and on real files always reported apart. **What it leaves open:** this is the project's largest risk to validity. A model can learn the simulator's habits instead of the task, and the break types and their frequencies are the team's assumptions.

## 2.9 Machine learning for reconciliation and settlement fails

Prior machine-learning work on this exact problem exists but is thin, and most of it is practice literature. Krimpas et al. (2026), in a peer-reviewed journal, used logistic regression on transaction-level post-trade data to predict missed settlement dates, with an out-of-sample AUC of 0.764, and used survival models for timing. Crema (2022), a master's thesis written with Euronext Securities Milan, studied about 208 million settlement instructions from 2018 to 2022 and used graph features to predict whether instructions settle or fail. Bertsch (2018), a Master of Engineering Management report sponsored by EquiLend, learned from users' past fixes to predict how securities-lending trade breaks are resolved; the report reports 98.67% accuracy for its best model, and its full text is restricted, so this figure is cited as reported and not checked. Patents show industry activity: Lopes et al. (2022), assigned to Accenture, claim a machine-learning system that sorts transaction entries into matched and unmatched sets, and Wellmann and Shiradhonkar (2023), assigned to Fidelity Information Services, describe predicting whether a trade will fail and its most likely reason. Broadridge launched a reconciliation platform built on machine-learning technology from the fintech firm Tookitaki (Hyde, 2019).

**What the project takes:** fail prediction is a measured, published task, and break resolution is learnable from past fixes. Both support the project's direction and confirm that neither is new on its own. **What it leaves open:** every source here reports accuracy, AUC or a product claim. None states a bound on how often an automatic match is wrong. A patent shows what a firm claims, not that a method works.

## 2.10 The gap, and the project's contribution

Each strand supplies one part of a trustworthy AI clerk, but no published work we found combines them for trade reconciliation: a matcher with a stated limit on wrong automatic matches, checks that catch a wrong match after it is made, a person approving every action, and an evaluation on held-out conditions with simulated and real results kept apart.

| Strand | Key works | What it gives | What it leaves open | Research question |
|---|---|---|---|---|
| Settlement fails and T+1 | Fleming & Garbade (2005); Gurrola-Perez et al. (2019); ECSDA (2023) | Causes and cost of fails; the deadline | No tools for the matching work itself | Motivation |
| RPA and operations AI | Lacity & Willcocks (2016); van der Aalst et al. (2018); Nizamov (2026) | Rules plus a governed AI layer | Breaks when inputs change; untested on data | RQ5 |
| Entity matching | Fellegi & Sunter (1969); Li et al. (2020); Peeters et al. (2025) | Pair scoring; a review band | No stated limit on wrong matches | RQ2 |
| Selective and conformal methods | Geifman & El-Yaniv (2017); Angelopoulos et al. (2024); Jin et al. (2026) | Finite-sample error control | Not yet applied to trade matching | RQ2, RQ3 |
| Document AI | Xu et al. (2020); Šimsa et al. (2023) | Reading varied layouts | No public trade confirmations | RQ1 (cut to a note) |
| Agents and safety | Yao et al. (2023); Debenedetti et al. (2025) | Tool use; injection defence | Weak small models; over-reliance | RQ4 (stretch) |
| Synthetic data and evaluation | Assefa et al. (2020); Kapoor & Narayanan (2023) | Answer keys; leakage rules | Simulator realism | RQ5 |
| ML for reconciliation and fails | Krimpas et al. (2026); Crema (2022); Bertsch (2018) | Fail prediction works; break fixes are learnable | Accuracy only; no error bound | RQ2, RQ3 |

**The contribution in one sentence.** The project's claim is not any single component, since each exists, but applying a selective-risk limit to trade matching, adding checks that catch wrong automatic matches after they are made, and testing the whole pipeline honestly on held-out conditions.
