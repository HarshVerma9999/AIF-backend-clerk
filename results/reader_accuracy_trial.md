# PDF reader accuracy: templates path, run `trial`

Generated 2026-12-14T05:44:34+00:00 by `python -m src.scorecard.reader --run trial` (3 s). Simulated contract notes; truth is the counterparty's own fills file.

- Notes read: 50 (0 rejected); execution lines: 147 printed, 147 read, 147 paired.
- All scored fields (a blank counts as missed): accuracy 94.65%, precision 100.00% (share of values given that are right).
- Never read (not on the PDF per line): none.

| Field | Lines | Read | Correct | Accuracy | Precision |
|---|---:|---:|---:|---:|---:|
| note_id | 147 | 147 | 147 | 100.00% | 100.00% |
| counterparty_id | 147 | 147 | 147 | 100.00% | 100.00% |
| account_ref | 147 | 147 | 147 | 100.00% | 100.00% |
| trade_date | 147 | 147 | 147 | 100.00% | 100.00% |
| order_id | 147 | 147 | 147 | 100.00% | 100.00% |
| venue_trade_id | 147 | 147 | 147 | 100.00% | 100.00% |
| execution_time_utc | 147 | 147 | 147 | 100.00% | 100.00% |
| venue_mic | 147 | 147 | 147 | 100.00% | 100.00% |
| isin | 147 | 147 | 147 | 100.00% | 100.00% |
| side | 147 | 147 | 147 | 100.00% | 100.00% |
| quantity | 147 | 147 | 147 | 100.00% | 100.00% |
| price | 147 | 147 | 147 | 100.00% | 100.00% |
| gross_consideration_signed | 147 | 147 | 147 | 100.00% | 100.00% |
| commission_amount | 147 | 110 | 110 | 74.83% | 100.00% |
| settlement_currency | 147 | 147 | 147 | 100.00% | 100.00% |
| intended_settlement_date | 147 | 147 | 147 | 100.00% | 100.00% |
| order_type | 147 | 11 | 11 | 7.48% | 100.00% |
| place_of_settlement | 147 | 147 | 147 | 100.00% | 100.00% |
| deliverer_participant_id | 147 | 147 | 147 | 100.00% | 100.00% |
| receiver_participant_id | 147 | 147 | 147 | 100.00% | 100.00% |
| trading_capacity | 147 | 147 | 147 | 100.00% | 100.00% |
| own_group_counterparty | 147 | 147 | 147 | 100.00% | 100.00% |

| Layout | Notes | Lines | Wrong values | Accuracy (all fields) |
|---|---:|---:|---:|---:|
| L1 | 14 | 47 | 0 | 95.45% |
| L2 | 8 | 24 | 0 | 95.27% |
| L3 | 11 | 25 | 0 | 94.18% |
| L4 | 7 | 20 | 0 | 92.27% |
| L5 | 6 | 15 | 0 | 97.58% |
| L6 | 4 | 16 | 0 | 92.33% |
