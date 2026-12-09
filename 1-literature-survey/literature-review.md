# Counterfoil: Literature Review

Dec 9, 2026 · Atharva Soundankar

## Literature review: scope and method

The review asks one question: what does prior work offer, and leave open, for an AI clerk that reconciles trades with a guaranteed limit on confident errors? It builds on the team's survey (proposal v2, section 2), reorganises it around the design decisions, adds a critical reading of each strand, and adds an eighth strand the team flagged as thin.

**Sources.** The core set is the about 60 references in `1-literature-survey/`: peer-reviewed papers in statistics, machine learning, databases and information systems; central bank working papers; EU regulation; and industry reports from ECSDA, Swift, SIFMA and DTCC. The added strand draws on a short web search for machine-learning work on reconciliation and settlement-fail prediction.

**Grading of evidence.** Each strand separates three kinds of source, because they carry different weight in an academic report:

- **Peer-reviewed research** (journals, NeurIPS, ICML, ICLR, VLDB, SIGMOD, KDD): strongest; can be cited for claims.
- **Official and central-bank sources** (EU regulation, Bank of England, NY Fed, ESMA): strong for facts and rules.
- **Industry and vendor material** (ECSDA, Swift, SIFMA, Deutsche Bank, vendor blogs): useful for context and practice; vendor figures are claims, not findings.

**Structure.** Seven strands follow the pipeline from problem to evaluation. Each gives the key works, what the project takes from them, and a critical note on limits.

## Literature review: seven strands

### 1. Settlement fails and the move to T+1

The literature agrees that many fails come from avoidable data and instruction errors, and that shorter cycles leave less time to catch them. Fleming and Garbade (2005) showed with Fed data from 1990 to 2004 that US Treasury fails are frequent and rise when borrowing a security costs about as much as failing; some come from plain miscommunication. Gurrola-Perez et al. (2019) modelled UK fails as a network in which one failed delivery triggers the next. ECSDA (2023) ranks lack of securities first among causes at European depositories, followed by instructions put “on hold” and late or missing matching. Swift (n.d.) names wrong safekeeping accounts and trade-data and amount mismatches as the top reasons instructions stay unmatched.

Regulation sets the deadline. CSDR (Regulation (EU) 909/2014; Delegated Regulation 2018/1229) introduced cash penalties for fails. The US moved to T+1 in May 2024; its after-action report shows affirmation rising from 73% to about 95% while fail rates held steady (SIFMA et al., 2024). The EU switches on 11 October 2027 ([ESMA, 2026](https://esma.europa.eu/press-news/esma-news/one-year-go-t1-settlement-regulatory-framework-complete-now-lets-make-it)), and the UK and Switzerland plan the same date ([CSSF](https://cssf.lu/en/t1-settlement-preparing-for-the-future-of-european-financial-markets)).

**What the project takes:** the fail is often outside a back office's control, but late matching and instruction errors are not; that is where the clerk acts. **Critical note:** the economics papers explain fails at market level but say little about the clerk's daily matching work. The US evidence also cuts both ways: faster affirmation did not lower fail rates, so the project should not promise fewer fails, only faster and safer handling of breaks.

### 2. From rules and RPA to governed AI in operations

Automation in operations has moved from rules engines to robotic process automation (RPA) and now to AI under human control. Lacity and Willcocks (2016) documented large savings from RPA at Telefónica O2 on stable, rule-bound tasks. Van der Aalst et al. (2018) named its limit: a robot copies clicks without understanding the process, so it breaks when inputs change shape. Arner et al. (2017) frame this inside RegTech, where compliance becomes a data problem. Cao (2022) notes that operations and post-trade get far less research attention than trading or credit. Nizamov (2026) proposes a dual-layer model for depositories: deterministic rules for routine cases and a controlled AI layer for exceptions.

**What the project takes:** the split of rules for the routine and governed AI for the rest. **Critical note:** Nizamov is a framework paper in a practitioner journal and is not tested on data; Lacity and Willcocks is a single case study. The strand supports the design idea but offers no measured benchmark to beat.

### 3. Record linkage and entity matching

Matching two records of one trade is record linkage, a field with a 50-year theory and strong modern methods. Fellegi and Sunter (1969) score each pair and use two thresholds: link, non-link, and a middle band for clerical review. Counterfoil's three answers are this middle band in modern form. Christen (2012) describes the standard pipeline of blocking, comparison and classification, and Magellan (Konda et al., 2016) made it practical. Deep learning (Mudgal et al., 2018; Barlaug & Gulla, 2021) and pre-trained language models (Li et al., 2020) lead current benchmarks, and large language models can match with few or no examples (Narayan et al., 2022; Peeters et al., 2025).

**What the project takes:** the blocking-then-scoring pipeline and the review band. **Critical note:** this literature optimises precision, recall and F1, and sets the review band by hand. None of it promises a maximum false-match rate, which is the property a back office needs. Benchmarks are product and citation records, whose errors are cheap; a false trade match is not.

### 4. Selective prediction, calibration and conformal methods

This strand supplies the maths for the stated error limit, the heart of RQ2. Chow (1970) first framed the trade-off between error and refusing to answer. Geifman and El-Yaniv (2017) brought selective classification to deep networks, choosing a rejection threshold with a guaranteed risk. A threshold only means something if scores are calibrated: Zadrozny and Elkan (2002) introduced isotonic calibration, and Guo et al. (2017) showed modern networks are often over-confident. Conformal prediction (Vovk et al., 2005; Angelopoulos & Bates, 2023) gives guarantees that hold for any model if calibration and test data are exchangeable, and Bates et al. (2021) and Angelopoulos et al. (2024) extend it to control any bounded loss. Tibshirani et al. (2019) and Barber et al. (2023) show how guarantees weaken under distribution shift. Jin et al. (2026) applied calibrated confidence and conformal risk control to field extraction from financial documents: at a 10% error target, raw model confidence let 0.1% to 7% of fields through, their method 49% to 72%, within target.

**What the project takes:** isotonic calibration plus a threshold chosen by an exact Clopper-Pearson upper bound on the error rate among accepted matches, corrected for the size of the threshold grid. **Critical note:** the team's key insight is sound: conformal risk control bounds the loss averaged over all candidate pairs, and since most pairs are obvious non-matches, that average looks good even when accepted matches are bad. Selective risk is the right target. Two limits remain. First, the guarantee needs several thousand calibration matches per condition, which only the simulator can supply, so the guarantee is formally about simulated data. Second, a new counterparty or layout breaks exchangeability; routing those to "Not sure" is safe but may send much of a real day to people. Jin et al. was read at abstract level only (vault note) and should be read in full before it is relied on.

### 5. Document AI for financial paperwork

Layout-aware models read text together with its position on the page and are the standard for forms. LayoutLM (Xu et al., 2020) and LayoutLMv3 (Huang et al., 2022) lead this line; Donut (Kim et al., 2022) reads the image without OCR. DocILE (Šimsa et al., 2023; 6,680 labelled business documents, some test layouts unseen) and FATURA (Limam et al., 2023; 10,000 invoices from 50 templates) allow held-out-layout testing.

**What the project takes:** a fine-tuned LayoutLM-family reader compared with templates and a prompted local model, plus field-level confidence. **Critical note:** no public dataset contains trade confirmations, so the reader trains on simulated documents and the benchmarks are only yardsticks. RQ1 is also the most crowded area commercially (Xceptor and others) and the least novel; keeping it secondary is right.

### 6. Language-model agents, retrieval and safety

Agents that alternate reasoning with tool calls (ReAct; Yao et al., 2023) and that learn when to call tools (Toolformer; Schick et al., 2023) make investigation possible. Retrieval-augmented generation (Lewis et al., 2020) grounds answers in rulebooks and fee schedules. Wang et al. (2024) survey agent designs; BloombergGPT (Wu et al., 2023) shows the value of finance data. Two risks matter. Prompt injection: text inside a document can instruct the model (Greshake et al., 2023); Debenedetti et al. (2025) defend by separating trusted control flow from untrusted data. Over-reliance: people stop checking a system that is usually right (Parasuraman et al., 2000), so interfaces must show uncertainty (Amershi et al., 2019).

**What the project takes:** read-only tools, a calculator tool for all arithmetic, a verifier that rechecks every cited number, documents passed as quoted data, and an approval screen that asks for a reason on overrides. **Critical note:** most agent results come from large hosted models; small local models via Ollama call tools far less reliably, which the team lists as a risk. BloombergGPT is a large proprietary model and is only loosely relevant to a local-model design.

### 7. Synthetic data and honest evaluation

Because real breaks are confidential, the project depends on simulation, and this strand sets the rules for doing it honestly. Assefa et al. (2020) set out the uses and pitfalls of synthetic finance data. PaySim (Lopez-Rojas et al., 2016) and the AML simulator of Altman et al. (2023) show a simulator with an answer key can support serious evaluation if its assumptions are stated. Patki et al. (2016) generate synthetic relational data that keeps real structure. Kapoor and Narayanan (2023) catalogue leakage that inflates ML results.

**What the project takes:** a simulator on a real public backbone, held-out layouts, counterparties and one break type, the planter and the matcher written by different people, and simulated and real scores reported separately. **Critical note:** this is the project's biggest validity risk. A model can learn the simulator's habits instead of the task, and the break types and frequencies are the team's assumptions. The practitioner review and the MT5 test are the only checks against that, and the MT5 report is a trader's view, not a back-office feed.

## Added strand 8: machine learning for reconciliation and settlement fails

Prior ML work on this exact problem exists but is thin, and most of it is grey literature: theses, patents and vendor material. None of it states an error limit. The team's survey lists this as a to-do; these sources can fill it.

| Source | Type | What it did | Relevance |
| --- | --- | --- | --- |
| [Krimpas et al. (2026)](https://www.risk.net/node/7964376), *Journal of Operational Risk* 21(4) | Peer-reviewed | Logistic regression on transaction-level post-trade data predicts missed settlement dates, out of sample AUC 0.764; Cox and Weibull models for timing; gradient boosting as a check | Strongest citation for fail prediction; shows past account behaviour predicts future fails |
| [Crema (2022)](https://thesis.unipd.it/retrieve/4be36b25-0747-4f2d-be2e-287a2d461e59/Crema_Luca.pdf), master's thesis, University of Padova, with Euronext Securities Milan | Thesis | About 208 million settlement instructions (2018 to 2022); a production neural network predicts settle or fail; graph features improve daily cash-imbalance forecasts for two of three clients | Evidence that a market infrastructure runs ML fail prediction in production; supports the network view of Gurrola-Perez et al. |
| [Bertsch (2018)](https://digitalcommons.dartmouth.edu/engs390/25), Dartmouth MEM report with EquiLend | Report (restricted) | Learned from users' past fixes to predict how they resolve securities-lending trade breaks; best model reported 98.67% accuracy | Closest prior work to break triage and resolution; access is restricted, so cite with care |
| [US Patent 11,416,867](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11416867) | Patent | ML model trained to match transaction entries and resolve trade breaks | Shows industry claims on ML reconciliation; patents are not evidence of performance |
| [US 2023/0252561 A1](https://patents.google.com/patent/US20230252561A1/en) | Patent application | ML predicts the likelihood that a trade fails and its most likely reason | Same as above, for fail prediction |
| [Broadridge with Tookitaki (FIA, 2019)](https://www.fia.org/marketvoice/articles/broadridge-teams-singapore-fintech-reduce-trade-reconciliation-inefficiencies) | Industry news | ML layer across reconciliation systems that learns matching rules and classifies breaks | Shows the commercial baseline the project competes with |

**What this adds to the review.** Fail prediction is now a measured, published task (AUC around 0.76), which supports the "predict and prevent" idea in the vault while confirming it is not novel. Break-resolution learning exists in practice, but the published work reports accuracy only, never a bound on confident errors. That strengthens the gap the project claims.

**How to use it.** Cite Krimpas et al. as peer-reviewed evidence. Cite Crema and Bertsch as practice evidence and say they are theses or reports. Mention patents only to show industry activity, never as proof that a method works.

## Synthesis: the gap and the research questions

Each strand supplies one part of a trustworthy AI clerk, but no published work combines them for trade reconciliation. The missing combination is a matcher with a stated limit on wrong automatic matches, an agent whose every claim is checked by code, and an evaluation on held-out conditions with simulated and real results kept apart.

| Strand | Key works | What it gives | What it leaves open | Research question |
| --- | --- | --- | --- | --- |
| Settlement fails and T+1 | Fleming & Garbade (2005); Gurrola-Perez et al. (2019); ECSDA (2023) | Causes and cost of fails; the deadline | No tools for the matching work itself | Motivation |
| RPA and operations AI | Lacity & Willcocks (2016); van der Aalst et al. (2018); Nizamov (2026) | Rules plus a governed AI layer | Breaks when inputs change; untested on data | RQ5 |
| Entity matching | Fellegi & Sunter (1969); Li et al. (2020); Peeters et al. (2025) | Pair scoring, a review band | No stated limit on false matches | RQ2 |
| Selective and conformal methods | Geifman & El-Yaniv (2017); Angelopoulos et al. (2024); Jin et al. (2026) | Finite-sample error control | Not yet applied to trade matching | RQ2, RQ3 |
| Document AI | Xu et al. (2020); Šimsa et al. (2023) | Reading varied layouts | No public trade confirmations | RQ1 |
| LLM agents and safety | Yao et al. (2023); Debenedetti et al. (2025) | Tool use, injection defence | Unchecked numbers; over-reliance; weak small models | RQ4 |
| Synthetic data and evaluation | Assefa et al. (2020); Kapoor & Narayanan (2023) | Answer keys; leakage rules | Simulator realism | RQ5 |
| ML for reconciliation and fails | Krimpas et al. (2026); Crema (2022); Bertsch (2018) | Fail prediction works (AUC about 0.76); break fixes are learnable | Accuracy only, no error bound | RQ2, RQ3 |

**The contribution in one sentence.** The project's claim to novelty is not any single component, since each exists, but applying a selective-risk guarantee to trade matching and testing the whole pipeline honestly under shift. The team's own notes agree: feature by feature nothing is unique, and the method itself is published for document reading.

**For the business audience.** The research says three things: fails are costly and the deadline is fixed; AI can match and explain well but nobody promises how often it is confidently wrong; and the maths to make that promise exists. Counterfoil puts the promise on the product.

## Review notes for the interim report

The team's survey is strong on methods and thin on direct prior work; these fixes would raise it before the interim report.

- [ ] **Add strand 8** (above): Krimpas et al. (2026) at minimum, as peer-reviewed evidence on fail prediction.
- [ ] **Read Jin et al. (2026) in full.** The vault says only the abstract was read, yet it is the main evidence the method works on financial documents.
- [ ] **Verify unchecked sources.** DECISIONS.md lists the Deutsche Bank survey numbers, the ECSDA claim and the UK taskforce claim as unverified.
- [ ] **Add the 2026 EU rules.** The survey cites the 2018 settlement-discipline rules; ESMA lists the amended RTS as Commission Delegated Regulation (EU) 2026/1536 ([ESMA](https://www.esma.europa.eu/el/node/215602)). Cite the ESMA T+1 date directly.
- [ ] **Separate grey literature.** Vendor and industry claims (A-Team on Duco, Deutsche Bank, DTCC, Euroclear) should be flagged as practice sources, not findings.
- [ ] **Explain the conformal-versus-selective choice in one paragraph** with a tiny worked example: 10,000 candidate pairs, 100 automatic matches, 5 wrong. Averaged over all pairs the error is 0.05%; among accepted matches it is 5%.
- [ ] **Drop or justify BloombergGPT.** It supports domain data, but the design uses small local models.
- [ ] **Fix APA details.** En dash in page ranges; LightGBM (Ke et al., 2017) and SHAP (Lundberg & Lee, 2017) are cited in the method but not discussed in the survey.
- [ ] **Fix the proposal leftover:** Table 5 "conformal threshold" should read "selective-risk threshold".

## Source verification

All 63 references were checked on 9 December 2026. All exist and none is fake; 14 entries had wrong or missing details, now corrected.

**How each was checked**

- **DOI record (Crossref), 27:** Amershi; Angelopoulos & Bates; Assefa; Barber; Barlaug; Bates; Cao; Chow; Christen; Fellegi; Greshake; Huang; Kapoor; Kim; Konda; Krimpas; Li; Mudgal; Narayan; Nizamov; Parasuraman; Patki; van der Aalst; Vovk; Wang; Xu; Zadrozny.
- **Proceedings, arXiv, journal or repository page, 23:** Altman; Angelopoulos et al. 2024; Arner; Bertsch; Crema; Debenedetti; Fleming; Geifman; Guo; Gurrola-Perez; Jin; Ke; Lacity; Lewis; Limam; Lopez-Rojas; Lundberg; Peeters; Schick; Šimsa; Tibshirani; Wu; Yao.
- **Official or industry page, 13:** Accelerated Settlement Taskforce; A-Team; Deutsche Bank; DTCC; ECSDA; ESMA; Euroclear; MetaQuotes; SIFMA et al.; Swift; Regulations 909/2014, 2018/1229 and 2026/1536.

**Corrections**

| Reference | What was wrong | Corrected to |
| --- | --- | --- |
| ECSDA (2023) | Title, date and document type | *Settlement efficiency considerations* \[Discussion paper\], November 2023 |
| Bertsch (2018) | Title cut off | *Implementing AI in post trade suite* |
| DTCC (2025) | Listed under the corporate author; the article has a named author | Wotton, V. (2025, September 16), published by DTCC |
| Deutsche Bank (2026) | Day and month missing | 2026, November 11 |
| Swift (2025) | The page carries no date; old retrieval date | n.d., retrieved December 9, 2026 |
| A-Team Insight (2026) | The page carries no date | n.d., retrieved December 9, 2026 |
| Accelerated Settlement Taskforce (2024) | Month missing | 2024, March |
| Arner et al. (2017) | Wrong last page | pp. 371–414 |
| Kim et al. (2022) | Pages missing | pp. 498–517 |
| Šimsa et al. (2023) | Pages missing; arXiv link instead of DOI | pp. 147–166; https://doi.org/10.1007/978-3-031-41679-8\_9 |
| Peeters et al. (2025) | Pages and DOI missing | pp. 529–541; https://doi.org/10.48786/edbt.2025.42 |
| Geifman & El-Yaniv (2017) | Pages missing | pp. 4878–4887 |
| Tibshirani et al. (2019) | Pages missing | pp. 2530–2540 |
| Altman et al. (2023) | Pages missing | pp. 29851–29874 |

**Claims in the text confirmed against sources**

- EU T+1 on 11 October 2027 (ESMA); the UK and Switzerland on the same date (CSSF).
- US affirmation up from 73% (end of January 2024) to nearly 95% (SIFMA, ICI & DTCC).
- Swift's top three reasons for unmatched instructions, and 51% of post-T+1 exceptions still resolved manually (ValueExchange study cited by Swift).
- Jin et al.: 0.1%–7% versus 49%–72% of fields auto-approved, under a 10% error target (arXiv).
- Krimpas et al.: AUC 0.764 (journal page).
- Fleming and Garbade: data period July 1990 to December 2004.
- FATURA: 10,000 invoices from 50 templates.
- The "Deutsche Bank survey numbers" come from a ValueExchange/ISSA survey of 205 firms (September 2026) quoted by Deutsche Bank; credit ValueExchange.

**Open items for the team**

- [ ] The vault calls Jin et al. an "OCBC paper", but the arXiv page shows no affiliation. Don't say OCBC unless the PDF confirms it.
- [ ] `2-data/README.md` lists MT5 deal-row columns citing MetaQuotes. The help page confirms the seven report blocks but not the deal columns; check against a real export.
- [ ] DocILE's "6,680 labelled documents" is not yet confirmed; check the paper.

## References (APA)

The team's list from `1-literature-survey/`, plus five sources added in this review (Bertsch, Crema, ESMA 2026, Krimpas et al., and Delegated Regulation 2026/1536). Every entry was checked on 9 December 2026.

A-Team Insight. (n.d.). *Duco maps a path towards agentic post-trade operations*. Retrieved December 9, 2026, from https://a-teaminsight.com/blog/duco-maps-a-path-towards-agentic-post-trade-operations/

Accelerated Settlement Taskforce. (2024, March). *Accelerated Settlement Taskforce report*. HM Treasury. https://assets.publishing.service.gov.uk/media/6603f31bc34a860011be762c/Accelerated\_Settlement\_Taskforce\_Report.pdf

Altman, E., Blanuša, J., von Niederhäusern, L., Egressy, B., Anghel, A., & Atasu, K. (2023). Realistic synthetic financial transactions for anti-money laundering models. In *Advances in Neural Information Processing Systems 36 (Datasets and Benchmarks Track)* (pp. 29851–29874).

Amershi, S., Weld, D., Vorvoreanu, M., Fourney, A., Nushi, B., Collisson, P., Suh, J., Iqbal, S., Bennett, P. N., Inkpen, K., Teevan, J., Kikin-Gil, R., & Horvitz, E. (2019). Guidelines for human-AI interaction. In *Proceedings of the 2019 CHI Conference on Human Factors in Computing Systems* (Paper 3). ACM. https://doi.org/10.1145/3290605.3300233

Angelopoulos, A. N., & Bates, S. (2023). Conformal prediction: A gentle introduction. *Foundations and Trends in Machine Learning, 16*(4), 494–591. https://doi.org/10.1561/2200000101

Angelopoulos, A. N., Bates, S., Fisch, A., Lei, L., & Schuster, T. (2024). Conformal risk control. In *Proceedings of the Twelfth International Conference on Learning Representations (ICLR 2024)*.

Arner, D. W., Barberis, J., & Buckley, R. P. (2017). FinTech, RegTech, and the reconceptualization of financial regulation. *Northwestern Journal of International Law & Business, 37*(3), 371–414.

Assefa, S. A., Dervovic, D., Mahfouz, M., Tillman, R. E., Reddy, P., & Veloso, M. (2020). Generating synthetic data in finance: Opportunities, challenges and pitfalls. In *Proceedings of the First ACM International Conference on AI in Finance (ICAIF ’20)*. ACM. https://doi.org/10.1145/3383455.3422554

Barber, R. F., Candès, E. J., Ramdas, A., & Tibshirani, R. J. (2023). Conformal prediction beyond exchangeability. *The Annals of Statistics, 51*(2), 816–845. https://doi.org/10.1214/23-AOS2276

Barlaug, N., & Gulla, J. A. (2021). Neural networks for entity matching: A survey. *ACM Transactions on Knowledge Discovery from Data, 15*(3), 1–37. https://doi.org/10.1145/3442200

Bates, S., Angelopoulos, A., Lei, L., Malik, J., & Jordan, M. I. (2021). Distribution-free, risk-controlling prediction sets. *Journal of the ACM, 68*(6), Article 43. https://doi.org/10.1145/3478535

Bertsch, S. (2018). *Implementing AI in post trade suite* \[Master of Engineering Management report, Dartmouth College; sponsor EquiLend\]. https://digitalcommons.dartmouth.edu/engs390/25

Cao, L. (2022). AI in finance: Challenges, techniques, and opportunities. *ACM Computing Surveys, 55*(3), Article 64. https://doi.org/10.1145/3502289

Chow, C. K. (1970). On optimum recognition error and reject tradeoff. *IEEE Transactions on Information Theory, 16*(1), 41–46. https://doi.org/10.1109/TIT.1970.1054406

Christen, P. (2012). *Data matching: Concepts and techniques for record linkage, entity resolution, and duplicate detection*. Springer. https://doi.org/10.1007/978-3-642-31164-2

Commission Delegated Regulation (EU) 2018/1229 of 25 May 2018 supplementing Regulation (EU) No 909/2014 with regard to regulatory technical standards on settlement discipline. (2018). *Official Journal of the European Union, L 230*.

Commission Delegated Regulation (EU) 2026/1536 of 6 July 2026 amending the regulatory technical standards laid down in Delegated Regulation (EU) 2018/1229 with regard to settlement discipline. (2026). *Official Journal of the European Union, L series*, 14 October 2026. http://data.europa.eu/eli/reg\_del/2026/1536/oj

Crema, L. (2022). *A graph approach to settlement instructions status prediction* \[Master's thesis, University of Padova\]. https://thesis.unipd.it/retrieve/4be36b25-0747-4f2d-be2e-287a2d461e59/Crema\_Luca.pdf

Debenedetti, E., Shumailov, I., Fan, T., Hayes, J., Carlini, N., Fabian, D., Kern, C., Shi, C., Terzis, A., & Tramèr, F. (2025). *Defeating prompt injections by design* (arXiv:2503.18813). arXiv. https://arxiv.org/abs/2503.18813

Deutsche Bank. (2026, November 11). *Five questions on AI in custody, clearing and fund services*. flow. https://flow.db.com/Topics/trust-and-securities-services/five-questions-on-ai-in-custody-clearing-and-fund-services

ECSDA. (2023, November). *Settlement efficiency considerations* \[Discussion paper\]. European Central Securities Depositories Association. https://ecsda.eu/wp-content/uploads/2023/11/2023\_11\_ECSDA\_Settlement\_report.pdf

ESMA. (2026, October 16). *One year to go for T+1 settlement: The regulatory framework is complete, now let's make it happen*. https://esma.europa.eu/press-news/esma-news/one-year-go-t1-settlement-regulatory-framework-complete-now-lets-make-it

Euroclear. (n.d.). *T+1 in Europe*. Retrieved November 24, 2026, from https://www.euroclear.com/campaigns/en/t1.html

Fellegi, I. P., & Sunter, A. B. (1969). A theory for record linkage. *Journal of the American Statistical Association, 64*(328), 1183–1210. https://doi.org/10.1080/01621459.1969.10501049

Fleming, M. J., & Garbade, K. D. (2005). Explaining settlement fails. *Current Issues in Economics and Finance, 11*(9). Federal Reserve Bank of New York.

Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. In *Advances in Neural Information Processing Systems 30* (pp. 4878–4887).

Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection. In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security* (pp. 79–90). ACM. https://doi.org/10.1145/3605764.3623985

Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. In *Proceedings of the 34th International Conference on Machine Learning* (PMLR 70, pp. 1321–1330).

Gurrola-Perez, P., He, J., & Harper, G. (2019). *Securities settlement fails network and buy-in strategies* (Staff Working Paper No. 821). Bank of England. https://www.bankofengland.co.uk/working-paper/2019/securities-settlement-fails-network-and-buy-in-strategies

Huang, Y., Lv, T., Cui, L., Lu, Y., & Wei, F. (2022). LayoutLMv3: Pre-training for document AI with unified text and image masking. In *Proceedings of the 30th ACM International Conference on Multimedia* (pp. 4083–4091). ACM. https://doi.org/10.1145/3503161.3548112

Jin, Y., Wang, Y., Han, Y., Kwan, C. Y. S., Song, W., Chiu, J.-C. K., Wong, C. H., Wong, T. K., Zhu, K. K., & Zhao, J. (2026). *Perception, layout, and validation: Calibrated confidence for reliable straight-through processing of financial documents* (arXiv:2609.20110). arXiv. https://arxiv.org/abs/2609.20110

Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. *Patterns, 4*(9), 100804. https://doi.org/10.1016/j.patter.2023.100804

Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A highly efficient gradient boosting decision tree. In *Advances in Neural Information Processing Systems 30* (pp. 3146–3154).

Kim, G., Hong, T., Yim, M., Nam, J., Park, J., Yim, J., Hwang, W., Yun, S., Han, D., & Park, S. (2022). OCR-free document understanding transformer. In *Computer Vision – ECCV 2022* (pp. 498–517). Springer. https://doi.org/10.1007/978-3-031-19815-1\_29

Konda, P., Das, S., Suganthan G. C., P., Doan, A., Ardalan, A., Ballard, J. R., Li, H., Panahi, F., Zhang, H., Naughton, J., Prasad, S., Krishnan, G., Deep, R., & Raghavendra, V. (2016). Magellan: Toward building entity matching management systems. *Proceedings of the VLDB Endowment, 9*(12), 1197–1208. https://doi.org/10.14778/2994509.2994535

Krimpas, G. A., Krimpas, N. A., Lampropoulos, S. D., & Thanasas, G. L. (2026). Can we predict settlement delays and failures? Transaction-level evidence on liquidity and operational frictions. *Journal of Operational Risk, 21*(4), 63–90. https://doi.org/10.21314/JOP.2026.011

Lacity, M. C., & Willcocks, L. P. (2016). Robotic process automation at Telefónica O2. *MIS Quarterly Executive, 15*(1), 21–35.

Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. In *Advances in Neural Information Processing Systems 33* (pp. 9459–9474).

Li, Y., Li, J., Suhara, Y., Doan, A., & Tan, W.-C. (2020). Deep entity matching with pre-trained language models. *Proceedings of the VLDB Endowment, 14*(1), 50–60. https://doi.org/10.14778/3421424.3421431

Limam, M., Dhiaf, M., & Kessentini, Y. (2023). *FATURA: A multi-layout invoice image dataset for document analysis and understanding* (arXiv:2311.11856). arXiv. https://arxiv.org/abs/2311.11856

Lopez-Rojas, E. A., Elmir, A., & Axelsson, S. (2016). PaySim: A financial mobile money simulator for fraud detection. In *Proceedings of the 28th European Modeling and Simulation Symposium (EMSS 2016)*.

Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. In *Advances in Neural Information Processing Systems 30* (pp. 4765–4774).

MetaQuotes. (n.d.). *Trading report*. MetaTrader 5 help. Retrieved November 24, 2026, from https://www.metatrader5.com/en/terminal/help/trading\_advanced/history\_report

Mudgal, S., Li, H., Rekatsinas, T., Doan, A., Park, Y., Krishnan, G., Deep, R., Arcaute, E., & Raghavendra, V. (2018). Deep learning for entity matching: A design space exploration. In *Proceedings of the 2018 International Conference on Management of Data (SIGMOD)* (pp. 19–34). ACM. https://doi.org/10.1145/3183713.3196926

Narayan, A., Chami, I., Orr, L., & Ré, C. (2022). Can foundation models wrangle your data? *Proceedings of the VLDB Endowment, 16*(4), 738–746. https://doi.org/10.14778/3574245.3574258

Nizamov, B. (2026). Governed autonomy for CSDs: A dual-layer AI framework built on an event-driven foundation. *Journal of Securities Operations & Custody, 18*(3), 249–259. https://doi.org/10.69554/ZEWK6311

Parasuraman, R., Sheridan, T. B., & Wickens, C. D. (2000). A model for types and levels of human interaction with automation. *IEEE Transactions on Systems, Man, and Cybernetics – Part A: Systems and Humans, 30*(3), 286–297. https://doi.org/10.1109/3468.844354

Patki, N., Wedge, R., & Veeramachaneni, K. (2016). The synthetic data vault. In *2016 IEEE International Conference on Data Science and Advanced Analytics (DSAA)* (pp. 399–410). IEEE. https://doi.org/10.1109/DSAA.2016.49

Peeters, R., Steiner, A., & Bizer, C. (2025). Entity matching using large language models. In *Proceedings of the 28th International Conference on Extending Database Technology (EDBT 2025)* (pp. 529–541). OpenProceedings. https://doi.org/10.48786/edbt.2025.42

Regulation (EU) No 909/2014 of the European Parliament and of the Council of 23 July 2014 on improving securities settlement in the European Union and on central securities depositories. (2014). *Official Journal of the European Union, L 257*, 1–72.

Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Hambro, E., Zettlemoyer, L., Cancedda, N., & Scialom, T. (2023). Toolformer: Language models can teach themselves to use tools. In *Advances in Neural Information Processing Systems 36*.

SIFMA, ICI, & DTCC. (2024). *T+1 after action report*. https://www.dtcc.com/-/media/t1-after-action-report.pdf

Šimsa, Š., Šulc, M., Uřičář, M., Patel, Y., Hamdi, A., Kocián, M., Skalický, M., Matas, J., Doucet, A., Coustaty, M., & Karatzas, D. (2023). DocILE benchmark for document information localization and extraction. In *Document Analysis and Recognition – ICDAR 2023* (pp. 147–166). Springer. https://doi.org/10.1007/978-3-031-41679-8\_9

Swift. (n.d.). *T+1: One year on… A new chapter begins. What we’re learning along the way*. Retrieved December 9, 2026, from https://www.swift.com/securities/preparing-t1-settlement/t1-one-year-new-chapter-begins/what-were-learning-along-way

Tibshirani, R. J., Foygel Barber, R., Candès, E., & Ramdas, A. (2019). Conformal prediction under covariate shift. In *Advances in Neural Information Processing Systems 32* (pp. 2530–2540).

van der Aalst, W. M. P., Bichler, M., & Heinzl, A. (2018). Robotic process automation. *Business & Information Systems Engineering, 60*(4), 269–272. https://doi.org/10.1007/s12599-018-0542-4

Vovk, V., Gammerman, A., & Shafer, G. (2005). *Algorithmic learning in a random world*. Springer. https://doi.org/10.1007/b106715

Wang, L., Ma, C., Feng, X., Zhang, Z., Yang, H., Zhang, J., Chen, Z., Tang, J., Chen, X., Lin, Y., Zhao, W. X., Wei, Z., & Wen, J. (2024). A survey on large language model based autonomous agents. *Frontiers of Computer Science, 18*(6), 186345. https://doi.org/10.1007/s11704-024-40231-1

Wotton, V. (2025, September 16). *Cracking the European T+1 code for APAC firms*. DTCC. https://www.dtcc.com/dtcc-connection/articles/2025/september/16/cracking-the-european-t1-code-for-apac-firms

Wu, S., Irsoy, O., Lu, S., Dabravolski, V., Dredze, M., Gehrmann, S., Kambadur, P., Rosenberg, D., & Mann, G. (2023). *BloombergGPT: A large language model for finance* (arXiv:2303.17564). arXiv. https://arxiv.org/abs/2303.17564

Xu, Y., Li, M., Cui, L., Huang, S., Wei, F., & Zhou, M. (2020). LayoutLM: Pre-training of text and layout for document image understanding. In *Proceedings of the 26th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining* (pp. 1192–1200). ACM. https://doi.org/10.1145/3394486.3403172

Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing reasoning and acting in language models. In *Proceedings of the Eleventh International Conference on Learning Representations (ICLR 2023)*.

Zadrozny, B., & Elkan, C. (2002). Transforming classifier scores into accurate multiclass probability estimates. In *Proceedings of the Eighth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 694–699). ACM. https://doi.org/10.1145/775047.775151
