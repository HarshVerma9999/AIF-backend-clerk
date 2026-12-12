# Eval harness: both domains on the shared engine (SIMULATED data, valid split)

Generated 2026-12-11T20:27:20 by `python -m src.evals`. Stated limit alpha = 0.001 (1 in 1,000), delta = 0.05. Main method: LightGBM with the stated limit; seen senders only.

| Domain | Method | auto-matched | wrong / auto | upper 95% | within 1 in 1,000 | to a person | unpaired | breaks hidden by a wrong match |
|---|---|---|---|---|---|---|---|---|
| trades | Exact rules only | 61.3% | 1 / 20,551 | 0.023% | yes | 38.6% | 0.0% | 1 |
| trades | Exact + tolerance rules | 95.2% | 1 / 31,907 | 0.015% | yes | 4.8% | 0.0% | 1 |
| trades | Exact + logistic regression, stated limit | 98.0% | 5 / 32,836 | 0.032% | yes | 1.8% | 0.2% | 5 |
| trades | Exact + LightGBM, plain 0.5 cut-off | 99.2% | 2 / 33,258 | 0.019% | yes | 0.5% | 0.3% | 2 |
| trades | Exact + LightGBM, stated limit | 98.7% | 2 / 33,067 | 0.019% | yes | 1.0% | 0.3% | 2 |
| payouts | Exact rules only | 60.6% | 0 / 3,633 | 0.082% | yes | 39.4% | 0.0% | 0 |
| payouts | Exact + tolerance rules | 96.2% | 0 / 5,768 | 0.052% | yes | 3.8% | 0.0% | 0 |
| payouts | Exact + logistic regression, stated limit | 98.6% | 0 / 5,914 | 0.051% | yes | 1.4% | 0.0% | 0 |
| payouts | Exact + LightGBM, plain 0.5 cut-off | 99.3% | 0 / 5,955 | 0.050% | yes | 0.7% | 0.0% | 0 |
| payouts | Exact + LightGBM, stated limit | 98.6% | 0 / 5,914 | 0.051% | yes | 1.4% | 0.0% | 0 |

| Domain | triage cases | real breaks | answered | wrong among answered (upper 95%) | model right | rules right | real breaks called false alarm | sent to a person by the guardrail |
|---|---|---|---|---|---|---|---|---|
| trades | 5,788 | 1,705 | 96.7% | 1.57% (1.87%) | 95.2% | 53.1% | 1 | 0 |
| payouts | 4,783 | 290 | 88.3% | 0.05% (0.15%) | 99.2% | 89.8% | 2 | 558 |

payouts settlement batches: 16 bank debits, 16 matched automatically, 0 planted batch breaks passed as matched, 0 flagged with no planted break, 0 unpaired.

## Pass rules

| Domain | Rule | Value | Limit | Result |
|---|---|---|---|---|
| trades | limit: upper 95% bound on wrong automatic matches | 0.000190383 | 0.001 | PASS |
| trades | automation: share auto-matched vs saved baseline | 0.986721 | 0.966721 | PASS |
| trades | triage: upper 95% bound on wrong answers | 0.0187429 | 0.05 | PASS |
| trades | triage: real breaks called a false alarm | 1 | 5 | PASS |
| payouts | limit: upper 95% bound on wrong automatic matches | 0.000506421 | 0.001 | PASS |
| payouts | automation: share auto-matched vs saved baseline | 0.986324 | 0.966324 | PASS |
| payouts | triage: upper 95% bound on wrong answers | 0.00148937 | 0.05 | PASS |
| payouts | triage: real breaks called a false alarm | 2 | 5 | PASS |
| payouts | batches: planted batch-total breaks passed as matched | 0 | 0 | PASS |
