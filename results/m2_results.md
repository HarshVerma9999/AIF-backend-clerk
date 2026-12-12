# M2 matcher results (SIMULATED data, validation split + five seeds; test set not scored)

## 1-2. Threshold method and ablation (seen brokers, LightGBM, stated limit)

| Variant | alpha | threshold | valid auto share | valid wrong | pooled wrong / auto | pooled upper 95% | within limit |
|---|---|---|---|---|---|---|---|
| v0: Bonferroni, grid 0.50-1.00 | 0.01 | 0.500 | 98.7% | 2 | 2 / 115839 | 0.005% | yes |
| v0: Bonferroni, grid 0.50-1.00 | 0.005 | 0.500 | 98.7% | 2 | 2 / 115839 | 0.005% | yes |
| v0: Bonferroni, grid 0.50-1.00 | 0.001 | 0.500 | 98.7% | 2 | 2 / 115839 | 0.005% | yes |
| Bonferroni, grid 0.10-1.00 | 0.01 | 0.100 | 98.5% | 2 | 2 / 115690 | 0.005% | yes |
| Bonferroni, grid 0.10-1.00 | 0.005 | 0.100 | 98.5% | 2 | 2 / 115690 | 0.005% | yes |
| Bonferroni, grid 0.10-1.00 | 0.001 | 0.100 | 98.5% | 2 | 2 / 115690 | 0.005% | yes |
| Fixed-sequence, grid 0.10-1.00 | 0.01 | 0.100 | 98.5% | 2 | 2 / 115690 | 0.005% | yes |
| Fixed-sequence, grid 0.10-1.00 | 0.005 | 0.100 | 98.5% | 2 | 2 / 115690 | 0.005% | yes |
| Fixed-sequence, grid 0.10-1.00 | 0.001 | 0.100 | 98.5% | 2 | 2 / 115690 | 0.005% | yes |
| Fixed-sequence, no rank_in_theirs | 0.01 | 0.100 | 97.9% | 1 | 2 / 114769 | 0.005% | yes |
| Fixed-sequence, no rank_in_theirs | 0.005 | 0.100 | 97.9% | 1 | 2 / 114769 | 0.005% | yes |
| Fixed-sequence, no rank_in_theirs | 0.001 | 0.100 | 97.9% | 1 | 2 / 114769 | 0.005% | yes |

## 3. Triage (tau = 0.3, classes seen in training: Date, Fee, Missing, Price, Quantity, false_alarm)

| Split | cases | real breaks | answered | error among answered (upper 95%) | model acc. if always answering | rules acc. | real break called false alarm | unseen-type cases sent to person |
|---|---|---|---|---|---|---|---|---|
| valid | 5776 | 1718 | 96.6% | 1.58% (1.88%) | 95.1% | 53.1% | 1 | 194 / 202 |
| valid_s1 | 3046 | 854 | 96.2% | 1.98% (2.46%) | 94.3% | 53.4% | 2 | 115 / 122 |
| valid_s2 | 2909 | 767 | 97.4% | 1.87% (2.35%) | 95.6% | 52.4% | 0 | 76 / 86 |
| valid_s3 | 2852 | 875 | 96.9% | 3.26% (3.87%) | 93.7% | 52.9% | 0 | 89 / 101 |
| valid_s4 | 3004 | 850 | 97.0% | 2.71% (3.26%) | 94.4% | 53.5% | 0 | 90 / 109 |
| valid_s5 | 2820 | 807 | 96.1% | 2.29% (2.82%) | 93.9% | 51.9% | 0 | 111 / 126 |

Mean |SHAP| on valid (predicted class): gross_rel 2.2766, px_rel 1.7441, comm_theirs_zero 1.1365, comm_rel 0.9218, sd_diff 0.9017, qty_rel 0.7022, px_rel_unit 0.3742, kind 0.3671

## 4. Field comparison after pairing (fixed-sequence matcher, alpha = 0.001, all brokers)

Matched clean: every field agrees. Matched with differences: paired, but a field differs, so the case goes to triage. A planted break passed as clean was paired and nothing flagged it.

| Split | Method | Automatic matches | Matched clean | Matched with differences | Planted breaks | Passed as clean | Clean trades flagged |
|---|---|---|---|---|---|---|---|
| valid | Exact rules only | 22,690 | 22,050 (55.1%) | 640 (1.6%) | 2092 | 0 | 442 |
| valid | Exact + tolerance rules | 38,057 | 36,289 (90.7%) | 1,768 (4.4%) | 2092 | 0 | 1188 |
| valid | Exact + LightGBM, stated limit | 35,150 | 32,651 (81.6%) | 2,499 (6.2%) | 2092 | 0 | 1146 |
| valid_s1 | Exact rules only | 11,407 | 11,095 (54.8%) | 312 (1.5%) | 1031 | 0 | 232 |
| valid_s1 | Exact + tolerance rules | 19,210 | 18,383 (90.8%) | 827 (4.1%) | 1031 | 0 | 580 |
| valid_s1 | Exact + LightGBM, stated limit | 17,890 | 16,677 (82.3%) | 1,213 (6.0%) | 1031 | 0 | 557 |
| valid_s2 | Exact rules only | 11,061 | 10,722 (54.7%) | 339 (1.7%) | 961 | 0 | 243 |
| valid_s2 | Exact + tolerance rules | 18,673 | 17,786 (90.7%) | 887 (4.5%) | 961 | 0 | 633 |
| valid_s2 | Exact + LightGBM, stated limit | 17,293 | 16,108 (82.1%) | 1,185 (6.0%) | 961 | 0 | 594 |
| valid_s3 | Exact rules only | 11,406 | 11,058 (55.4%) | 348 (1.7%) | 1046 | 0 | 254 |
| valid_s3 | Exact + tolerance rules | 19,021 | 18,184 (91.1%) | 837 (4.2%) | 1046 | 0 | 566 |
| valid_s3 | Exact + LightGBM, stated limit | 17,461 | 16,265 (81.4%) | 1,196 (6.0%) | 1046 | 0 | 554 |
| valid_s4 | Exact rules only | 11,299 | 10,978 (54.7%) | 321 (1.6%) | 1018 | 0 | 227 |
| valid_s4 | Exact + tolerance rules | 19,168 | 18,319 (91.3%) | 849 (4.2%) | 1018 | 0 | 571 |
| valid_s4 | Exact + LightGBM, stated limit | 17,667 | 16,471 (82.0%) | 1,196 (6.0%) | 1018 | 0 | 549 |
| valid_s5 | Exact rules only | 11,493 | 11,160 (55.7%) | 333 (1.7%) | 980 | 0 | 241 |
| valid_s5 | Exact + tolerance rules | 19,091 | 18,272 (91.3%) | 819 (4.1%) | 980 | 0 | 567 |
| valid_s5 | Exact + LightGBM, stated limit | 17,718 | 16,536 (82.6%) | 1,182 (5.9%) | 980 | 0 | 572 |

Where each planted break ended up (valid, Exact + LightGBM, stated limit):

| Break type | Total | Matched with differences | Sent to a person | Break queue | Passed as clean |
|---|---|---|---|---|---|
| Account | 226 | 194 | 31 | 1 | 0 |
| Date | 300 | 255 | 45 | 0 | 0 |
| Duplicate | 198 | 0 | 195 | 3 | 0 |
| Fee | 345 | 315 | 30 | 0 | 0 |
| Missing | 295 | 0 | 8 | 287 | 0 |
| Price | 351 | 286 | 56 | 9 | 0 |
| Quantity | 377 | 304 | 48 | 25 | 0 |
