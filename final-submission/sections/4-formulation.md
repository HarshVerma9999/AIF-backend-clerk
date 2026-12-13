# Formulation

The system is a pipeline of small parts. Plain code, or a small trained model, makes every decision that counts. A language model, where one is used at all, only drafts text, and a verifier and a person check that text.

## The matching task

Each record is one side of a trade: a booking in our own books, or a confirmation from a broker. The task is to decide, for every record, one of three answers:

- **Matched**, with the partner record;
- **Not matched**, because no record on the other side can be its partner;
- **Not sure**, because a person must decide.

This is record linkage between two files, as described by Fellegi and Sunter (1969), with one change: the system may abstain. To keep the work small, only pairs that share a trade date and an instrument are compared. This is the blocking step of record-linkage practice (Christen, 2012).

## Three stages

1. **Exact rules.** A pair whose key fields are all equal is matched at once. This is what a clerk's spreadsheet already does. It is also the baseline every other method must beat.
2. **Tolerance rules.** A second baseline allows small, known differences, such as a price rounded to fewer decimals or a time cut to the minute.
3. **A pair scorer with a stated limit.** For pairs the exact rules did not settle, a gradient-boosted tree model, LightGBM (Ke et al., 2017), scores how likely the two records are the same trade. It reads 18 comparison features: relative differences in quantity, price, gross amount and commission; differences in trade date, settlement date and execution time, including whether the time gap is a whole number of hours; whether accounts and order references agree; and how many rival candidates each record has. A logistic regression is fitted alongside as a simpler comparison. The model never reads the answer key; its training labels come from the scorecard, for the training and calibration days only.

## The stated limit

The limit is written as α = 1 in 1,000: at most 0.1% of automatic matches may be wrong. A score threshold is acceptable only if the system can show, with 95% confidence, that the wrong share among the matches it would make is below α. This is selective classification (Chow, 1970; Geifman & El-Yaniv, 2017), applied to a limit set in advance.

- Thresholds are tested on held-apart calibration days, from strictest to loosest, and testing stops at the first threshold that fails. This is fixed-sequence testing, so testing many thresholds does not raise the chance of a false pass.
- At each threshold, the wrong share is bounded with the exact one-sided Clopper–Pearson interval (Clopper & Pearson, 1934). The exact-rule matches are counted in that share too.
- If no threshold passes, the model makes no automatic match at all, and those cases are Not sure.

The exact bound makes the limit honest about sample size. Even with zero wrong matches, the bound falls below 1 in 1,000 only after about three thousand checked matches. Section 5 shows what this means on our data.

## The doubt rule

Even above the threshold, a record is sent to a person in two situations:

- two candidate partners score close to each other;
- the broker was never seen in training.

Every automatic match carries its field comparison, so a match with differences is visible as such.

## Triage of breaks

A matched pair with differences, or an unpaired record, is a case for the break queue. A classifier names the break type (price, quantity, fee, date, account, missing, duplicate) or calls it a false alarm. It answers only above a confidence threshold τ chosen on calibration days, and a break type it never saw in training goes to a person. SHAP values (Lundberg & Lee, 2017) explain each answer.

## Investigation and the approval gate

For a real break, an agent pipeline gathers the evidence and drafts a message to the broker:

- The pipeline follows the tool-using pattern of Yao et al. (2023).
- A verifier checks every number and record identifier in the draft against the evidence. A claim it cannot trace is rejected.
- Text inside a broker's document is treated as data, never as an instruction, because of the prompt-injection risk described by Greshake et al. (2023).
- The orchestrator is the only part that can send, and only after a named person approves the exact draft. If the person edits the draft, the edited text is what is sent.
- In this prototype, "send" writes to an in-memory outbox and to the audit trail.

The design follows the human-in-the-loop guidance of Parasuraman et al. (2000) and Amershi et al. (2019).

## The audit trail, the clerk's verdicts and learning

- **The audit trail.** Every verdict, agent step and approval is a row in an append-only table. Each row's SHA-256 hash covers the row before it, so a changed row breaks the chain from that point on, and a one-line command shows whether the chain is intact.
- **The clerk's verdicts.** On the dashboard, the clerk gives a fixed-choice verdict on each Not sure case, with a note for the next clerk. The six choices are: same trade, not the same trade, the partner is another record, a real break of a named type, a false alarm, and the system was wrong.
- **Learning.** A guarded learning round refits the matcher on these verdicts. The new model is promoted only if it still passes the stated limit and pairs no fewer records. Verdicts that contradict each other are held for a second person. Retraining is a batch job a person starts, never live.

## Catching a wrong automatic match after it is made

Three safety nets were designed for this:

1. **An audit sample.** A person checks a random share of each day's automatic matches. This gives a measured wrong share with its exact bound, and automatic matching stops if the bound passes the limit.
2. **A displaced-partner check.** A wrong match leaves the true partner over, and that leftover record is compared with the matches already made.
3. **A second opinion.** An independent simple checker reviews each match, and a person looks wherever it disagrees.
