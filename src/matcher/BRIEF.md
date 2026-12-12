# Matcher: brief for Atharva (owner from M2)

> **11 Dec 2026, engine and adapter split (capstone milestone 2, on `yash/m2-engine`).** This folder is now
> one engine for every back office. Trade field names moved to `config/domains/trades.yaml` and
> `src/domains/trades.py`; the payout domain is `config/domains/payouts.yaml` and `src/domains/payouts.py`.
> Call `Matcher(TRADES)` instead of `Matcher()`. The trade numbers in `results/` are unchanged (see
> DECISIONS.md). Please review: you own this folder.

The code in this folder is a **v0 drafted with Claude Code** so the interim report could show
real numbers on 8 December. You own it from now on: review it, change anything, and say so in
the final report.

## The seam (do not break it)

- **In:** `src.ingest.readers.read_split(folder)` gives two tables in the shared record format
  (`src/common/contracts.py`), plus `data/reference/instruments.csv`.
- **Out:** for each method, `matches` (ours_id, theirs_id, stage, score, differences) and a status per record:
  `matched`, `not_sure` or `unpaired`.
- **Labels:** only through `src.scorecard.labels.label_pairs(pairs, split, purpose="train")` (matching)
  and `label_records(record_ids, split, purpose="train")` (triage, M2), and only for `train`, `cal_fit`
  and `cal_select`. Validation and test labels raise `PermissionError`.
- **Never** open `answer_key.csv` or import `src.simulator.world` / `src.simulator.generate`.
  `tests/test_core.py` checks this.

## What v0 does

1. `candidates.exact_rules`: unique exact match on broker, ISIN, side, quantity, price, dates,
   account and order reference.
2. `candidates.candidate_pairs`: blocking (same broker, ISIN, side; trade dates within 2 business days),
   security names resolved to ISINs with RapidFuzz, top 8 candidates per confirmation, 18 features.
3. `scorer.PairScorer`: LightGBM (main) and logistic regression (baseline); isotonic calibration on `cal_fit`.
4. `pipeline.select_threshold_on_matches`: equation (3) on `cal_select`, Clopper-Pearson at delta/|grid|,
   applied to the matches the system actually makes (after the doubt rule), plus the exact-rule matches
   on the same days, because the limit is on every automatic match (A1; fixed-sequence counts them too).
   The pair-level version from
   the proposal is kept as `scorer.select_threshold` for comparison.
5. Doubt rule: two pairs above the threshold for one record means Not sure for both.
   Brokers not seen in training go to Not sure.
6. `compare.differences` (A1): plain code compares the fields of every automatic match, as listed under
   `comparison:` in the domain spec. A match is clean, or matched with differences (flagged for triage).
   The price allowance is half a unit in the last decimal each broker actually printed, not a fixed half penny.

## What M2 adds

Run `python run_all.py` once (builds `data/sim/`), then `python run_m2.py`. It writes
`results/m2_results.json` and `results/m2_results.md`. The M1 numbers do not change: the defaults of
`Matcher()` are still v0.

1. `pipeline.select_threshold_fixed_sequence`: thresholds tested from strictest to loosest, each at the
   full level 1 - delta, stopping at the first that fails. No Bonferroni split, so the grid can be wide
   and fine. Choose it with `Matcher(threshold_method="fixed_sequence", grid=...)`.
2. `Matcher(features=...)` for ablations. `run_m2.py` drops `rank_in_theirs`.
3. `triage.py`: cases are matched pairs whose money, date, account or reference fields differ, and
   unpaired records. LightGBM names the class (false alarm or a break type); the answer is Not sure
   when its confidence is under tau (chosen on `cal_select` by the same fixed-sequence rule, error
   target 5%) or when the case's pattern of differing fields never appeared in training. SHAP gives
   the fields behind each answer (`Triage.reasons`). `triage.rules_baseline` is the plain-rules baseline.
4. `candidates.pair_differences`: the field differences, shared by blocking and triage.

**Separation (CLAUDE.md rule 8).** The M2 code was written with Claude Code in a session that had
also written the Stage 3 planter (`src/notegen`, PR #5) and read a summary of the M1 planter. The
features were not changed for M2, but the triage classes and the decision to treat an unseen pattern
of differing fields as Not sure were written knowing which break types exist. Say so in the report.

## M2 findings (simulated data, validation split + five seeds, seen brokers; test set not scored)

Full tables: `results/m2_results.md`.

- **Threshold.** The limit still never binds. With the grid widened to 0.10-1.00 (step 0.005), both
  Bonferroni and fixed-sequence pick the floor, 0.10, for alpha = 0.01, 0.005 and 0.001. Pooled over
  the six splits: 2 wrong in 115,690 automatic matches (upper 95% 0.005%), against 2 in 115,839 at
  v0's 0.50. The scorer separates the v0 data too cleanly for the grid or the test method to matter;
  a harder data set (Stage 3, PR #5) is needed before the choice is visible. **Proposal:** adopt
  fixed-sequence with the wide grid, because it never loses power to a finer grid. The default stays v0 until
  you decide.
- **Ablation.** Without `rank_in_theirs`: the same 2 wrong matches, and automatic share on valid
  98.5% -> 97.9%. Its 90.6% share of the gain importance overstates its value; the other features
  carry nearly the same information.
- **Triage.** tau = 0.30 (the grid floor: the 5% target does not bind either). On valid: 5,776 cases,
  96.6% answered, 1.58% wrong among answered (upper 95% 1.88%); across seeds 1.6-3.3% (upper at most
  3.9%). Plain-rules baseline: 53% right (it flags every lookalike difference as a break). Account,
  the break type never seen in training, went to Not sure in 194 of 202 cases on valid (2 were called
  Missing). The main error: when a Price or Quantity break is so large that the matcher leaves both
  records unpaired, triage calls them Missing (18 Price and 52 Quantity cases on valid). Duplicates
  rarely reach triage, because the doubt rule already sends them to Not sure. Ranking by money at
  risk and deadline (4.5) is not built yet.
- **SHAP** works (shap 0.54.1, numpy 2.5.1; the earlier numba clash is gone). The fields that drive
  triage most are gross_rel, px_rel, comm_theirs_zero, comm_rel and sd_diff.

## Section 4.4: pair-level or match-level certification (for the team decision)

Equation (2) defines the risk as P(wrong | the system matched automatically). Equation (3) as written
counts every calibration pair with p >= lambda. That includes pairs that the doubt rule then sends
to Not sure, so it measures a set of pairs the system never matches. v0 counts the matches the system
actually makes (after the doubt rule; `select_threshold_on_matches`). On v0 data the two give very
different thresholds at alpha = 0.001: 0.99 at the pair level and 0.50 at the match level. Both stay
within the limit on validation.

**Proposed wording for (3):** "let m(lambda) be the number of automatic matches the system makes on
the calibration set at threshold lambda (pairs with p >= lambda and no rival above lambda for either
record), and k(lambda) the number of those that are not the same trade." **Caveat to state:** the
doubt rule links pairs that share a record, so the matches are not strictly independent draws. The
bound treats them as independent; the seeds check suggests this is harmless here.

## Open points for you

- Decide on fixed-sequence (above) and the match-level wording, then update 4.4.
- Re-run on the Stage 3 data once Yash's reader exists (issue #7); the limit may bind there.
- Transformer cross-encoder comparison: skipped for now (decided 9 Dec 2026).
- Triage: ranking by money at risk and time to deadline; reduce the "large break called Missing" error.
