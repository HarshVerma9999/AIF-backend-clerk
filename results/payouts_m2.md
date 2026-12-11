# Payout domain on the shared engine (SIMULATED data, valid split; test split not scored)

Generated 2026-12-11T20:16:15 by `python run_payouts.py` on run `eval` (60 days, 60,000 transfers). Stated limit alpha = 0.001 (1 in 1,000), delta = 0.05; threshold by fixed-sequence testing over 0.10-1.00 (step 0.005).

## Matching our ledger against partner payout lines (seen partners)

| Method | auto-matched | wrong / auto | upper 95% | within limit | sent to a person | unpaired |
|---|---|---|---|---|---|---|
| Exact rules only | 60.6% | 0 / 3,633 | 0.082% | yes | 39.4% | 0.0% |
| Exact + tolerance rules | 96.2% | 0 / 5,768 | 0.052% | yes | 3.8% | 0.0% |
| Exact + logistic regression, stated limit | 98.6% | 0 / 5,914 | 0.051% | yes | 1.4% | 0.0% |
| Exact + LightGBM, plain 0.5 cut-off | 99.3% | 0 / 5,955 | 0.050% | yes | 0.7% | 0.0% |
| Exact + LightGBM, stated limit | 98.6% | 0 / 5,914 | 0.051% | yes | 1.4% | 0.0% |

Threshold chosen on cal_select: {'logreg@0.01': 0.1, 'logreg@0.005': 0.1, 'logreg@0.001': 0.1, 'lgbm@0.01': 0.1, 'lgbm@0.005': 0.1, 'lgbm@0.001': 0.1}.

## Settlement batches (many-to-one)

16 bank batch debits; 16 matched automatically (100.0%); 0 planted batch-total breaks passed as matched (upper 95% 17.075%); 0 of 0 planted batch-total breaks caught; 0 flagged with no planted break; 0 valid payout lines on no bank batch. One batch per partner per day is too few to certify a 1-in-1,000 limit on batches alone: the upper bound is shown, not claimed.

## Triage of the cases left

4783 cases (290 real breaks); tau = 0.3. Answered 100.0%, wrong among answered 0.82% (upper 95% 1.06%); model accuracy if always answering 99.2%; plain rules 89.8%; real breaks called a false alarm: 14.

The held-out partner layout and break type are only in the locked test split, so this valid split does not exercise them; no partner or break type is listed one by one here.
