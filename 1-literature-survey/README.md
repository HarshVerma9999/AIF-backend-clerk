# 1. Literature survey

**Owner: Krishna Mathur** (survey of prior work, the gap table, and the reference list in APA style)

> Source: the project proposal, version 2 (1 December 2026), in [`proposal/`](../proposal/). If this page and the proposal ever disagree, fix both.

What is on this page:

- Seven strands of prior work (2.1 to 2.7)
- The gap this project addresses, with Table 1 (2.8)
- The full reference list, in APA style

Rubric weight: the literature survey is 10 points of 50 in the proposal, 10 in the interim report and 5 in the final report. References are 5 points in each.

**Final report (12 December 2026).** The final survey is [`final-submission/sections/2-literature.md`](../final-submission/sections/2-literature.md), and the one reference list for the whole report is [`final-submission/references.md`](../final-submission/references.md). They supersede the text below, which is kept as the interim version. The fix list in `literature-review.md` and its three open items were applied there; see `docs/explain/k1.md`.

**To do for the interim report** (done)

- Add prior work on machine learning for reconciliation and for predicting settlement fails, if any is found. The survey is thin there.
- Check the sources nobody has verified yet: the Deutsche Bank survey numbers, the ECSDA claim and the UK taskforce claim.
- Change page ranges from a hyphen to an en dash for strict APA style.
- Reference check done on 9 December 2026: every entry verified against DOI records, publisher, arXiv or proceedings pages and official sources; corrections applied.

---

## Literature survey
## 2.1 Settlement, fails and the move to T+1
The economics of settlement fails have been studied for two decades. Fleming and Garbade (2005) used Federal Reserve data from 1990 to 2004 and showed that fails in US Treasuries are common, that they rise when the cost of borrowing securities is close to the cost of failing, and that some are simply caused by miscommunication between buyer and seller. Gurrola-Perez et al. (2019) studied UK gilt and equity settlement at the Bank of England and modelled fails as a network, where one failed delivery causes the next; their concern was how buy-ins can break these chains. Industry reports add the causes seen day to day. ECSDA (2023) names lack of securities as the main cause of fails at European depositories, followed by instructions put on hold and late or missing matching. Swift (n.d.) lists wrong safekeeping accounts, trade data mismatches and settlement amount mismatches as the top reasons instructions stay unmatched.

Regulation is tightening the timetable. CSDR introduced cash penalties for fails in the EU (Regulation (EU) No 909/2014; Commission Delegated Regulation (EU) 2018/1229). The US moved to T+1 in May 2024, and its after-action report records affirmation rates rising from 73% to about 95% while fail rates stayed near their old levels (SIFMA et al., 2024). The UK taskforce plan requires electronic confirmation on trade date and a shared standard for standing settlement instructions (Accelerated Settlement Taskforce, 2024). Our reading of this literature is that the fail itself is often outside a back office's control, but the matching and instruction errors that cause late settlement are not. That is the part an AI clerk can address.

## 2.2 From rules and robotic process automation to AI in operations
Back-office automation started with rules engines and, more recently, robotic process automation (RPA), in which software robots repeat the clicks a clerk would make. Lacity and Willcocks (2016) documented an early RPA programme at Telefónica O2 and found large savings on stable, rule-bound tasks. Van der Aalst et al. (2018) pointed out the limit of the approach: RPA copies a process without understanding it, so it breaks when the input changes shape. Arner et al. (2017) placed this kind of automation inside the wider growth of RegTech, where compliance itself becomes a data problem. Cao (2022) surveys AI across finance and notes that operations and post-trade receive far less academic attention than trading or credit. Closest to our setting, Nizamov (2026) proposes a dual-layer exception model for central securities depositories in which deterministic rules handle routine cases and a controlled AI layer handles the rest under human oversight. That is the same split we use, but described at the level of an infrastructure provider rather than tested on data.

## 2.3 Record linkage and entity matching
Matching two records of the same trade is a case of record linkage. Fellegi and Sunter (1969) gave the classic probabilistic model: each candidate pair gets a score, and two thresholds split pairs into links, non-links and a middle band for clerical review. Our three answers are a modern version of that middle band. Christen (2012) describes the full pipeline of blocking, comparison and classification that most systems still follow, and Konda et al. (2016) built Magellan to make that pipeline practical for engineers. Deep learning moved the field to learned representations (Mudgal et al., 2018; Barlaug & Gulla, 2021), and pre-trained language models now give strong results on benchmark sets (Li et al., 2020). Large language models can also match records with few or no examples (Narayan et al., 2022; Peeters et al., 2025). What this line of work rarely does is promise a maximum error rate. Its usual targets are precision, recall and F1, and the Fellegi-Sunter middle band is usually set by hand.

## 2.4 Selective prediction, calibration and conformal methods
The idea that a classifier may decline to answer goes back to Chow (1970), who showed the trade-off between error and rejection. Geifman and El-Yaniv (2017) brought selective classification to deep networks and showed how to choose a rejection threshold with a guaranteed risk. A score can only be thresholded sensibly if it is calibrated. Zadrozny and Elkan (2002) introduced isotonic calibration for classifier scores, and Guo et al. (2017) showed that modern neural networks are often over-confident. Conformal prediction (Vovk et al., 2005; Angelopoulos & Bates, 2023) gives finite-sample guarantees that hold whatever the model, provided calibration and test data are exchangeable. Bates et al. (2021) and Angelopoulos et al. (2024) extended the method from coverage to the control of any bounded loss. A loss averaged over all candidate pairs is not enough for our purpose, because most pairs are obvious non-matches. A back office needs a limit on the error rate among the pairs the system accepts, which is the selective risk of Geifman and El-Yaniv (2017). Exchangeability fails when a new document layout or counterparty appears, and work on covariate shift (Tibshirani et al., 2019; Barber et al., 2023) shows how guarantees weaken in that case. Jin et al. (2026) recently combined calibrated confidence with conformal risk control for field extraction from financial documents. At a 10% error target the models' own confidence let only 0.1% to 7% of fields through without review, while their method let 49% to 72% through and stayed within the target. We take this as evidence that the method works on financial documents. Our application is different: we bound errors in matching trades, not in reading fields.

## 2.5 Document AI for financial paperwork
Confirmations arrive as PDFs, scans and emails with many layouts. Layout-aware transformers read text together with its position on the page (Xu et al., 2020; Huang et al., 2022), and OCR-free models read the image directly (Kim et al., 2022). Public benchmarks let us compare against published results. DocILE contains 6,680 labelled business documents, with part of its test set in layouts absent from training (Šimsa et al., 2023), and FATURA has 10,000 generated invoices from 50 templates with a set-up that holds whole templates out (Limam et al., 2023). Neither contains trade confirmations, so they serve as yardsticks rather than training data.

## 2.6 Language-model agents, retrieval and safety
Agents that alternate between reasoning and calling tools were described by Yao et al. (2023) in ReAct, and Schick et al. (2023) showed that models can learn when to call a tool. Retrieval-augmented generation grounds answers in a document store (Lewis et al., 2020), which in our case holds rulebooks, fee schedules and settlement instructions. Wang et al. (2024) survey agent designs more broadly, and Wu et al. (2023) show the value of domain data for finance language models. Two risks matter in a back office. The first is prompt injection: text inside a document can instruct the model to do something else (Greshake et al., 2023). Debenedetti et al. (2025) propose separating trusted control flow from untrusted data so that injected text cannot change what the system does. We follow that pattern. The second is over-reliance. Parasuraman et al. (2000) describe levels of automation and warn that people stop checking a system that is usually right, and Amershi et al. (2019) give design guidelines for showing users when and why an AI is uncertain.

## 2.7 Synthetic data and honest evaluation
Real trade breaks are confidential, so research in this area depends on simulation. Assefa et al. (2020) set out the uses and pitfalls of synthetic data in finance. PaySim (Lopez-Rojas et al., 2016) and the anti-money-laundering simulator of Altman et al. (2023) show that a simulator with a known answer key can support serious model evaluation if its assumptions are stated. Patki et al. (2016) describe how to generate synthetic relational data that keeps the structure of the real thing. The danger is that a model learns the simulator rather than the task. Kapoor and Narayanan (2023) catalogue the forms of data leakage that inflate machine learning results, and their list guided our rules on hold-outs and on keeping the break planter and the matcher in different hands.

## 2.8 Gap addressed by this project
Table 1 summarises the strands above. Each one supplies part of what a trustworthy AI clerk needs, but we have not found work that puts them together for trade reconciliation: a matcher with a stated error limit, an agent that investigates breaks with every claim checked by code, and an evaluation on held-out layouts with simulated and real results kept apart.

**Table 1. Summary of prior work and the gap this project addresses**

| **Strand**                      | **Representative work**                                                | **What it gives us**           | **What it leaves open**                           |
|---------------------------------|------------------------------------------------------------------------|--------------------------------|---------------------------------------------------|
| Settlement fails and T+1        | Fleming & Garbade (2005); Gurrola-Perez et al. (2019); ECSDA (2023)    | Causes and cost of fails       | No tools for the matching work itself             |
| RPA and operations AI           | Lacity & Willcocks (2016); van der Aalst et al. (2018); Nizamov (2026) | Rules plus a governed AI layer | Breaks when inputs change; little testing on data |
| Entity matching                 | Fellegi & Sunter (1969); Li et al. (2020); Peeters et al. (2025)       | Pair scoring, a review band    | No stated limit on false matches                  |
| Conformal and selective methods | Bates et al. (2021); Angelopoulos et al. (2024); Jin et al. (2026)     | Finite-sample error control    | Not yet applied to trade matching                 |
| Document AI                     | Xu et al. (2020); Šimsa et al. (2023)                                  | Reading varied layouts         | No public trade confirmations                     |
| LLM agents and safety           | Yao et al. (2023); Debenedetti et al. (2025)                           | Tool use, injection defence    | Unchecked numbers, over-reliance                  |


---

## References
Accelerated Settlement Taskforce. (2024). *Accelerated Settlement Taskforce report*. HM Treasury. https://assets.publishing.service.gov.uk/media/6603f31bc34a860011be762c/Accelerated_Settlement_Taskforce_Report.pdf

A-Team Insight. (n.d.). *Duco maps a path towards agentic post-trade operations*. Retrieved December 9, 2026, from https://a-teaminsight.com/blog/duco-maps-a-path-towards-agentic-post-trade-operations/

Altman, E., Blanuša, J., von Niederhäusern, L., Egressy, B., Anghel, A., & Atasu, K. (2023). Realistic synthetic financial transactions for anti-money laundering models. In *Advances in Neural Information Processing Systems 36 (Datasets and Benchmarks Track)* (pp. 29851-29874).

Amershi, S., Weld, D., Vorvoreanu, M., Fourney, A., Nushi, B., Collisson, P., Suh, J., Iqbal, S., Bennett, P. N., Inkpen, K., Teevan, J., Kikin-Gil, R., & Horvitz, E. (2019). Guidelines for human-AI interaction. In *Proceedings of the 2019 CHI Conference on Human Factors in Computing Systems* (Paper 3). ACM. https://doi.org/10.1145/3290605.3300233

Angelopoulos, A. N., & Bates, S. (2023). Conformal prediction: A gentle introduction. *Foundations and Trends in Machine Learning, 16*(4), 494-591. https://doi.org/10.1561/2200000101

Angelopoulos, A. N., Bates, S., Fisch, A., Lei, L., & Schuster, T. (2024). Conformal risk control. In *Proceedings of the Twelfth International Conference on Learning Representations (ICLR 2024)*.

Arner, D. W., Barberis, J., & Buckley, R. P. (2017). FinTech, RegTech, and the reconceptualization of financial regulation. *Northwestern Journal of International Law & Business, 37*(3), 371-414.

Assefa, S. A., Dervovic, D., Mahfouz, M., Tillman, R. E., Reddy, P., & Veloso, M. (2020). Generating synthetic data in finance: Opportunities, challenges and pitfalls. In *Proceedings of the First ACM International Conference on AI in Finance (ICAIF ’20)*. ACM. https://doi.org/10.1145/3383455.3422554

Barber, R. F., Candès, E. J., Ramdas, A., & Tibshirani, R. J. (2023). Conformal prediction beyond exchangeability. *The Annals of Statistics, 51*(2), 816-845. https://doi.org/10.1214/23-AOS2276

Barlaug, N., & Gulla, J. A. (2021). Neural networks for entity matching: A survey. *ACM Transactions on Knowledge Discovery from Data, 15*(3), 1-37. https://doi.org/10.1145/3442200

Bates, S., Angelopoulos, A., Lei, L., Malik, J., & Jordan, M. I. (2021). Distribution-free, risk-controlling prediction sets. *Journal of the ACM, 68*(6), Article 43. https://doi.org/10.1145/3478535

Cao, L. (2022). AI in finance: Challenges, techniques, and opportunities. *ACM Computing Surveys, 55*(3), Article 64. https://doi.org/10.1145/3502289

Chow, C. K. (1970). On optimum recognition error and reject tradeoff. *IEEE Transactions on Information Theory, 16*(1), 41-46. https://doi.org/10.1109/TIT.1970.1054406

Christen, P. (2012). *Data matching: Concepts and techniques for record linkage, entity resolution, and duplicate detection*. Springer. https://doi.org/10.1007/978-3-642-31164-2

Commission Delegated Regulation (EU) 2018/1229 of 25 May 2018 supplementing Regulation (EU) No 909/2014 with regard to regulatory technical standards on settlement discipline. (2018). *Official Journal of the European Union, L 230*.

Debenedetti, E., Shumailov, I., Fan, T., Hayes, J., Carlini, N., Fabian, D., Kern, C., Shi, C., Terzis, A., & Tramèr, F. (2025). *Defeating prompt injections by design* (arXiv:2503.18813). arXiv. https://arxiv.org/abs/2503.18813

Deutsche Bank. (2026, November 11). *Five questions on AI in custody, clearing and fund services*. flow. https://flow.db.com/Topics/trust-and-securities-services/five-questions-on-ai-in-custody-clearing-and-fund-services

ECSDA. (2023, November). *Settlement efficiency considerations* \[Discussion paper\]. European Central Securities Depositories Association. https://ecsda.eu/wp-content/uploads/2023/11/2023_11_ECSDA_Settlement_report.pdf

Euroclear. (n.d.). *T+1 in Europe*. Retrieved November 24, 2026, from https://www.euroclear.com/campaigns/en/t1.html

Fellegi, I. P., & Sunter, A. B. (1969). A theory for record linkage. *Journal of the American Statistical Association, 64*(328), 1183-1210. https://doi.org/10.1080/01621459.1969.10501049

Fleming, M. J., & Garbade, K. D. (2005). Explaining settlement fails. *Current Issues in Economics and Finance, 11*(9). Federal Reserve Bank of New York.

Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. In *Advances in Neural Information Processing Systems 30* (pp. 4878-4887).

Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection. In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security* (pp. 79-90). ACM. https://doi.org/10.1145/3605764.3623985

Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. In *Proceedings of the 34th International Conference on Machine Learning* (PMLR 70, pp. 1321-1330).

Gurrola-Perez, P., He, J., & Harper, G. (2019). *Securities settlement fails network and buy-in strategies* (Staff Working Paper No. 821). Bank of England. https://www.bankofengland.co.uk/working-paper/2019/securities-settlement-fails-network-and-buy-in-strategies

Huang, Y., Lv, T., Cui, L., Lu, Y., & Wei, F. (2022). LayoutLMv3: Pre-training for document AI with unified text and image masking. In *Proceedings of the 30th ACM International Conference on Multimedia* (pp. 4083-4091). ACM. https://doi.org/10.1145/3503161.3548112

Jin, Y., Wang, Y., Han, Y., Kwan, C. Y. S., Song, W., Chiu, J.-C. K., Wong, C. H., Wong, T. K., Zhu, K. K., & Zhao, J. (2026). *Perception, layout, and validation: Calibrated confidence for reliable straight-through processing of financial documents* (arXiv:2609.20110). arXiv. https://arxiv.org/abs/2609.20110

Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. *Patterns, 4*(9), 100804. https://doi.org/10.1016/j.patter.2023.100804

Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A highly efficient gradient boosting decision tree. In *Advances in Neural Information Processing Systems 30* (pp. 3146-3154).

Kim, G., Hong, T., Yim, M., Nam, J., Park, J., Yim, J., Hwang, W., Yun, S., Han, D., & Park, S. (2022). OCR-free document understanding transformer. In *Computer Vision – ECCV 2022* (pp. 498-517). Springer. https://doi.org/10.1007/978-3-031-19815-1_29

Konda, P., Das, S., Suganthan G. C., P., Doan, A., Ardalan, A., Ballard, J. R., Li, H., Panahi, F., Zhang, H., Naughton, J., Prasad, S., Krishnan, G., Deep, R., & Raghavendra, V. (2016). Magellan: Toward building entity matching management systems. *Proceedings of the VLDB Endowment, 9*(12), 1197-1208. https://doi.org/10.14778/2994509.2994535

Lacity, M. C., & Willcocks, L. P. (2016). Robotic process automation at Telefónica O2. *MIS Quarterly Executive, 15*(1), 21-35.

Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. In *Advances in Neural Information Processing Systems 33* (pp. 9459-9474).

Li, Y., Li, J., Suhara, Y., Doan, A., & Tan, W.-C. (2020). Deep entity matching with pre-trained language models. *Proceedings of the VLDB Endowment, 14*(1), 50-60. https://doi.org/10.14778/3421424.3421431

Limam, M., Dhiaf, M., & Kessentini, Y. (2023). *FATURA: A multi-layout invoice image dataset for document analysis and understanding* (arXiv:2311.11856). arXiv. https://arxiv.org/abs/2311.11856

Lopez-Rojas, E. A., Elmir, A., & Axelsson, S. (2016). PaySim: A financial mobile money simulator for fraud detection. In *Proceedings of the 28th European Modeling and Simulation Symposium (EMSS 2016)*.

Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. In *Advances in Neural Information Processing Systems 30* (pp. 4765-4774).

MetaQuotes. (n.d.). *Trading report*. MetaTrader 5 help. Retrieved November 24, 2026, from https://www.metatrader5.com/en/terminal/help/trading_advanced/history_report

Mudgal, S., Li, H., Rekatsinas, T., Doan, A., Park, Y., Krishnan, G., Deep, R., Arcaute, E., & Raghavendra, V. (2018). Deep learning for entity matching: A design space exploration. In *Proceedings of the 2018 International Conference on Management of Data (SIGMOD)* (pp. 19-34). ACM. https://doi.org/10.1145/3183713.3196926

Narayan, A., Chami, I., Orr, L., & Ré, C. (2022). Can foundation models wrangle your data? *Proceedings of the VLDB Endowment, 16*(4), 738-746. https://doi.org/10.14778/3574245.3574258

Nizamov, B. (2026). Governed autonomy for CSDs: A dual-layer AI framework built on an event-driven foundation. *Journal of Securities Operations & Custody, 18*(3), 249-259. https://doi.org/10.69554/ZEWK6311

Parasuraman, R., Sheridan, T. B., & Wickens, C. D. (2000). A model for types and levels of human interaction with automation. *IEEE Transactions on Systems, Man, and Cybernetics – Part A: Systems and Humans, 30*(3), 286-297. https://doi.org/10.1109/3468.844354

Patki, N., Wedge, R., & Veeramachaneni, K. (2016). The synthetic data vault. In *2016 IEEE International Conference on Data Science and Advanced Analytics (DSAA)* (pp. 399-410). IEEE. https://doi.org/10.1109/DSAA.2016.49

Peeters, R., Steiner, A., & Bizer, C. (2025). Entity matching using large language models. In *Proceedings of the 28th International Conference on Extending Database Technology (EDBT 2025)* (pp. 529-541). OpenProceedings. https://doi.org/10.48786/edbt.2025.42

Regulation (EU) No 909/2014 of the European Parliament and of the Council of 23 July 2014 on improving securities settlement in the European Union and on central securities depositories. (2014). *Official Journal of the European Union, L 257*, 1-72.

Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Hambro, E., Zettlemoyer, L., Cancedda, N., & Scialom, T. (2023). Toolformer: Language models can teach themselves to use tools. In *Advances in Neural Information Processing Systems 36*.

SIFMA, ICI, & DTCC. (2024). *T+1 after action report*. https://www.dtcc.com/-/media/t1-after-action-report.pdf

Šimsa, Š., Šulc, M., Uřičář, M., Patel, Y., Hamdi, A., Kocián, M., Skalický, M., Matas, J., Doucet, A., Coustaty, M., & Karatzas, D. (2023). DocILE benchmark for document information localization and extraction. In *Document Analysis and Recognition – ICDAR 2023* (pp. 147-166). Springer. https://doi.org/10.1007/978-3-031-41679-8_9

Swift. (n.d.). *T+1: One year on… A new chapter begins. What we’re learning along the way*. Retrieved December 9, 2026, from https://www.swift.com/securities/preparing-t1-settlement/t1-one-year-new-chapter-begins/what-were-learning-along-way

Tibshirani, R. J., Foygel Barber, R., Candès, E., & Ramdas, A. (2019). Conformal prediction under covariate shift. In *Advances in Neural Information Processing Systems 32* (pp. 2530-2540).

van der Aalst, W. M. P., Bichler, M., & Heinzl, A. (2018). Robotic process automation. *Business & Information Systems Engineering, 60*(4), 269-272. https://doi.org/10.1007/s12599-018-0542-4

Vovk, V., Gammerman, A., & Shafer, G. (2005). *Algorithmic learning in a random world*. Springer. https://doi.org/10.1007/b106715

Wang, L., Ma, C., Feng, X., Zhang, Z., Yang, H., Zhang, J., Chen, Z., Tang, J., Chen, X., Lin, Y., Zhao, W. X., Wei, Z., & Wen, J. (2024). A survey on large language model based autonomous agents. *Frontiers of Computer Science, 18*(6), 186345. https://doi.org/10.1007/s11704-024-40231-1

Wotton, V. (2025, September 16). *Cracking the European T+1 code for APAC firms*. DTCC. https://www.dtcc.com/dtcc-connection/articles/2025/september/16/cracking-the-european-t1-code-for-apac-firms

Wu, S., Irsoy, O., Lu, S., Dabravolski, V., Dredze, M., Gehrmann, S., Kambadur, P., Rosenberg, D., & Mann, G. (2023). *BloombergGPT: A large language model for finance* (arXiv:2303.17564). arXiv. https://arxiv.org/abs/2303.17564

Xu, Y., Li, M., Cui, L., Huang, S., Wei, F., & Zhou, M. (2020). LayoutLM: Pre-training of text and layout for document image understanding. In *Proceedings of the 26th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining* (pp. 1192-1200). ACM. https://doi.org/10.1145/3394486.3403172

Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing reasoning and acting in language models. In *Proceedings of the Eleventh International Conference on Learning Representations (ICLR 2023)*.

Zadrozny, B., & Elkan, C. (2002). Transforming classifier scores into accurate multiclass probability estimates. In *Proceedings of the Eighth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 694-699). ACM. https://doi.org/10.1145/775047.775151

