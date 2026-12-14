# PDF reader accuracy: templates path, run `trial_hard`

Generated 2026-12-14T05:44:40+00:00 by `python -m src.scorecard.reader --run trial_hard` (5 s). Simulated contract notes; truth is the counterparty's own fills file.

- Notes read: 50 (0 rejected); execution lines: 121 printed, 121 read, 121 paired.
- All scored fields (a blank counts as missed): accuracy 88.77%, precision 100.00% (share of values given that are right).
- Never read (not on the PDF per line): none.

| Field | Lines | Read | Correct | Accuracy | Precision |
|---|---:|---:|---:|---:|---:|
| note_id | 121 | 121 | 121 | 100.00% | 100.00% |
| counterparty_id | 121 | 121 | 121 | 100.00% | 100.00% |
| account_ref | 121 | 121 | 121 | 100.00% | 100.00% |
| trade_date | 121 | 121 | 121 | 100.00% | 100.00% |
| order_id | 121 | 66 | 66 | 54.55% | 100.00% |
| venue_trade_id | 121 | 37 | 37 | 30.58% | 100.00% |
| execution_time_utc | 121 | 121 | 121 | 100.00% | 100.00% |
| venue_mic | 121 | 121 | 121 | 100.00% | 100.00% |
| isin | 121 | 121 | 121 | 100.00% | 100.00% |
| side | 121 | 121 | 121 | 100.00% | 100.00% |
| quantity | 121 | 121 | 121 | 100.00% | 100.00% |
| price | 121 | 121 | 121 | 100.00% | 100.00% |
| gross_consideration_signed | 121 | 121 | 121 | 100.00% | 100.00% |
| commission_amount | 121 | 70 | 70 | 57.85% | 100.00% |
| settlement_currency | 121 | 121 | 121 | 100.00% | 100.00% |
| intended_settlement_date | 121 | 121 | 121 | 100.00% | 100.00% |
| order_type | 121 | 12 | 12 | 9.92% | 100.00% |
| place_of_settlement | 121 | 121 | 121 | 100.00% | 100.00% |
| deliverer_participant_id | 121 | 121 | 121 | 100.00% | 100.00% |
| receiver_participant_id | 121 | 121 | 121 | 100.00% | 100.00% |
| trading_capacity | 121 | 121 | 121 | 100.00% | 100.00% |
| own_group_counterparty | 121 | 121 | 121 | 100.00% | 100.00% |

| Layout | Notes | Lines | Wrong values | Accuracy (all fields) |
|---|---:|---:|---:|---:|
| L1 | 8 | 19 | 0 | 90.91% |
| L2 | 17 | 36 | 0 | 87.63% |
| L3 | 3 | 4 | 0 | 85.23% |
| L4 | 10 | 26 | 0 | 88.81% |
| L5 | 6 | 22 | 0 | 89.88% |
| L6 | 6 | 14 | 0 | 87.99% |
