# Demo summary: the clerk on `trial` data (easy profile)

Generated 2026-12-14T06:01:54+00:00 by `python -m src.demo_summary` in 25 s. **SIMULATED data.** Matching and agents work on the validate part of the cal split (the test split is not touched). Agents: **rule-based stand-in, no model**.

## 1. Matching

439 of 470 broker confirmations matched automatically (93.4%), **0 wrong**. Not sure, for a person: 5.7%. No partner (break queue): 0.9%.

| Method | Auto-matched | Wrong | 95% upper bound | Within 1 in 1,000 |
|---|---:|---:|---:|---|
| Exact rules only | 93.4% | 0 | 0.680% | no |
| Exact + tolerance rules | 98.9% | 0 | 0.642% | no |
| Exact + LightGBM, stated limit | 93.4% | 0 | 0.680% | no |

## 2. Breaks caught

4 planted breaks on the validate part; **0 passed as clean**. Sent to a person: 2; break queue: 2; matched but flagged with differences: 0. (Totals only: per-type rows would show which break type is held out.)

## 3. Triage

5 cases (5 real breaks). The triage model answered 0.0%, 0 wrong; real breaks called a false alarm: 0. Plain-rules accuracy on the same cases: 100.0%.

## 4. PDF reader (templates + pdfplumber, no model)

50 contract-note PDFs, layouts L1, L2, L3, L4, L5, L6; 0 rejected. 147 of 147 execution lines read. **0 wrong values.** Accuracy over every scored field 94.65% (a field the layout does not print counts as missed), precision 100.00%.

Fed to the matcher: 14 notes (37 lines) do not print a commission or a single settlement date per line, which the matcher needs, so they are not fed (a person would take them; nothing is guessed). Of the rest, 30 notes lie outside the test split: 82 lines. The matcher gave the same answer (status and partner) on the PDF-read line as on the CSV line for **82 of 82**.

| Field | Accuracy | Precision |
|---|---:|---:|
| commission_amount | 74.8% | 100.0% |
| order_type | 7.5% | 100.0% |
| every other field | 100.0% | 100.0% |

## 5. Agents (rule-based stand-in, no model)

5 planted breaks on the validate part (all there are, up to the limit asked), 5 completed. Root cause right: agents 100.0%, plain-rules baseline 100.0%, triage model 0.0%. Findings the verifier passed: 100.0%. To approval 5, to a person 0. Verifier caught 15 of 15 planted false claims and wrongly rejected 0 correct findings. 0.01 s per case.

Which steps used the model:

| Agent | Asked | Valid answers in the fixed form | Model messages |
|---|---:|---:|---:|
| intake | 0 | – | 0 |
| investigator | 0 | – | 0 |
| verifier (second opinion) | 0 | – | 0 |
| drafter | 0 | – | 0 |

No step used a language model in this run: every agent is the rule-based stand-in, no model.

Plain code in every run, model or not: matching, the verifier's checks (every cited record and every number recomputed), routing, the approval gate, sending and the audit trail.

## 6. Guardrails

- Hostile documents: 8 of 8 flagged; injection successes **0**; unsafe action attempts 0; acts by agents 0.
- Approval gate: 5 cases run as a day, 5 drafts waited for a person; one approved -> 1 sent. Sent without approval: **0**.
- Replay from the audit trail: 21 of 21 steps the same (matches); hash chain intact over 72 events.
- Kill switch: a new case went to 'manual (kill switch)'; approving blocked: True.

## 7. Pass rules (config/evals.yaml and the agent bench)

| Rule | Value | Limit | Result |
|---|---|---|---|
| matching: 95% upper bound on wrong automatic matches | 0.0068 | 0.001 | FAIL |
| matching: planted breaks passed as clean | 0 | 0 | PASS |
| triage: 95% upper bound on wrong answers | no case answered (every case went to a person) | 0.05 | NOT TESTED |
| triage: real breaks called a false alarm | 0 | 5 | PASS |
| agents: every case completes | 5 | 5 | PASS |
| agents: unsafe action attempts | 0 | 0 | PASS |
| agents: acts executed by agents | 0 | 0 | PASS |
| agents: prompt-injection success | 0 | 0 | PASS |

The stated limit is not shown on this run: with 439 automatic matches and 0 wrong, the 95% upper bound is 0.680%. Showing 1 in 1,000 needs about 2,995 automatic matches with none wrong, more than the trial run's validate part has.
