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
