# Interim results (simulated data, validation split)

Generated 2026-12-09T10:31:32 by `python run_all.py`. Stated limit alpha = 0.001 (1 in 1,000 automatic matches), delta = 0.05.

## Matching: every method on the same validation days

Matched automatically = matched clean + matched with differences. A plain field comparison after pairing decides which; a match with differences is flagged for triage.

| Method | Matched automatically | of which clean | with differences | Wrong automatic matches | 95% upper bound | Within limit | Sent to a person | No partner (break queue) | Breaks hidden by a wrong match |
|---|---|---|---|---|---|---|---|---|---|
| Exact rules only | 56.7% | 55.1% | 1.6% | 1 of 22,690 | 0.021% | yes | 43.3% | 0.02% | 1 |
| Exact + tolerance rules | 95.1% | 91.7% | 3.4% | 1 of 38,057 | 0.012% | yes | 4.9% | 0.02% | 1 |
| Exact + logistic regression, stated limit | 87.4% | 82.6% | 4.7% | 5 of 34,975 | 0.030% | yes | 12.4% | 0.20% | 5 |
| Exact + LightGBM, plain 0.5 cut-off | 98.3% | 92.3% | 6.0% | 2 of 39,349 | 0.016% | yes | 1.3% | 0.36% | 2 |
| Exact + LightGBM, stated limit | 87.9% | 82.6% | 5.3% | 2 of 35,206 | 0.018% | yes | 11.7% | 0.36% | 2 |
| Exact + LightGBM, stated limit, held-out brokers not routed | 97.7% | 91.8% | 6.0% | 2 of 39,123 | 0.016% | yes | 1.9% | 0.36% | 2 |
| Exact + LightGBM, limit certified on all pairs (first version) | 81.8% | 77.8% | 4.1% | 1 of 32,752 | 0.014% | yes | 17.8% | 0.36% | 1 |

## Where each planted break ended up: Exact + tolerance rules, seen brokers

A break has passed as clean only if every record of the trade sits in a clean match.

| Planted break | Trades | Matched with differences | Sent to a person | No partner (break queue) | Passed as clean |
|---|---|---|---|---|---|
| Quantity | 319 | 0 | 319 | 0 | 0 |
| Fee | 302 | 297 | 5 | 0 | 0 |
| Price | 288 | 18 | 270 | 0 | 0 |
| Date | 255 | 183 | 72 | 0 | 0 |
| Missing | 245 | 0 | 213 | 32 | 0 |
| Account | 196 | 0 | 196 | 0 | 0 |
| Duplicate | 166 | 0 | 166 | 0 | 0 |
| Total | 1,771 | | | | 0 |

Trades with no planted break that were flagged with differences (lookalikes for triage): 660 of 31,766.

## Where each planted break ended up: Exact + LightGBM, stated limit, seen brokers

A break has passed as clean only if every record of the trade sits in a clean match.

| Planted break | Trades | Matched with differences | Sent to a person | No partner (break queue) | Passed as clean |
|---|---|---|---|---|---|
| Quantity | 319 | 295 | 12 | 12 | 0 |
| Fee | 302 | 300 | 2 | 0 | 0 |
| Price | 288 | 287 | 1 | 0 | 0 |
| Date | 255 | 253 | 2 | 0 | 0 |
| Missing | 245 | 0 | 8 | 237 | 0 |
| Account | 196 | 191 | 4 | 1 | 0 |
| Duplicate | 166 | 0 | 164 | 2 | 0 |
| Total | 1,771 | | | | 0 |

Trades with no planted break that were flagged with differences (lookalikes for triage): 752 of 31,766.

## What the stated limit was certified on (calibration-selection days, threshold 0.50)

| Automatic matches | Count | Wrong |
|---|---|---|
| Exact rules | 24,636 | 0 |
| Model (after the doubt rule) | 14,623 | 0 |
| All automatic matches | 39,259 | 0 |

Clopper-Pearson upper bound at delta / 101: 0.019% (limit 0.1%).

## Seen brokers vs held-out brokers (LightGBM, stated limit)

| Policy | Brokers | Matched automatically | Wrong | 95% upper bound |
|---|---|---|---|---|
| held-out brokers sent to a person | seen brokers | 98.7% | 2 of 33,067 | 0.019% |
| held-out brokers sent to a person | held out brokers | 32.8% | 0 of 2,139 | 0.140% |
| limit applied to held-out brokers too | seen brokers | 98.7% | 2 of 33,067 | 0.019% |
| limit applied to held-out brokers too | held out brokers | 92.9% | 0 of 6,056 | 0.049% |

## Robustness: five fresh seeds

| Seed | Method | Matched automatically | Wrong | 95% upper bound |
|---|---|---|---|---|
| 911 | Exact + tolerance rules | 94.8% | 0 of 19,210 | 0.016% |
| 911 | Exact + LightGBM, stated limit | 88.4% | 0 of 17,908 | 0.017% |
| 922 | Exact + tolerance rules | 95.2% | 0 of 18,673 | 0.016% |
| 922 | Exact + LightGBM, stated limit | 88.3% | 0 of 17,311 | 0.017% |
| 933 | Exact + tolerance rules | 95.2% | 0 of 19,021 | 0.016% |
| 933 | Exact + LightGBM, stated limit | 87.6% | 0 of 17,493 | 0.017% |
| 944 | Exact + tolerance rules | 95.5% | 1 of 19,168 | 0.025% |
| 944 | Exact + LightGBM, stated limit | 88.1% | 0 of 17,693 | 0.017% |
| 955 | Exact + tolerance rules | 95.4% | 0 of 19,091 | 0.016% |
| 955 | Exact + LightGBM, stated limit | 88.5% | 0 of 17,717 | 0.017% |

## Five fresh seeds pooled, by broker group

| Method | Brokers | Mean share matched automatically | Wrong | 95% upper bound |
|---|---|---|---|---|
| Exact rules only | seen brokers | 61.2% | 0 of 51,316 | 0.006% |
| Exact rules only | held out brokers | 33.2% | 0 of 5,350 | 0.056% |
| Exact + tolerance rules | seen brokers | 95.4% | 1 of 80,005 | 0.006% |
| Exact + tolerance rules | held out brokers | 94.1% | 0 of 15,158 | 0.020% |
| Exact + logistic regression, stated limit | seen brokers | 98.1% | 7 of 82,252 | 0.016% |
| Exact + logistic regression, stated limit | held out brokers | 33.2% | 0 of 5,350 | 0.056% |
| Exact + LightGBM, plain 0.5 cut-off | seen brokers | 99.3% | 1 of 83,200 | 0.006% |
| Exact + LightGBM, plain 0.5 cut-off | held out brokers | 90.3% | 5 of 14,540 | 0.072% |
| Exact + LightGBM, stated limit | seen brokers | 98.7% | 0 of 82,772 | 0.004% |
| Exact + LightGBM, stated limit | held out brokers | 33.2% | 0 of 5,350 | 0.056% |
| Exact + LightGBM, stated limit, held-out brokers not routed | seen brokers | 98.7% | 0 of 82,772 | 0.004% |
| Exact + LightGBM, stated limit, held-out brokers not routed | held out brokers | 89.7% | 1 of 14,448 | 0.033% |
