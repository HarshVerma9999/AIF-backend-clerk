# Matcher: brief for Atharva (owner from M2)

The code in this folder is a **v0 drafted with Claude Code** so the interim report could show
real numbers on 8 December. You own it from now on: review it, change anything, and say so in
the final report.

## The seam (do not break it)

- **In:** `src.ingest.readers.read_split(folder)` gives two tables in the shared record format
  (`src/common/contracts.py`), plus `data/reference/instruments.csv`.
- **Out:** for each method, `matches` (ours_id, theirs_id, stage, score, differences) and a status per record:
  `matched`, `not_sure` or `unpaired`.
- **Labels:** only through `src.scorecard.labels.label_pairs(pairs, split, purpose="train")`, and only
  for `train`, `cal_fit` and `cal_select`. Validation and test labels raise `PermissionError`.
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
   on the same days, because the limit is on every automatic match. The pair-level version from
   the proposal is kept as `scorer.select_threshold` for comparison.
5. Doubt rule: two pairs above the threshold for one record means Not sure for both.
   Brokers not seen in training go to Not sure.
6. `compare.differences`: plain code compares the fields of every automatic match. A match is clean,
   or matched with differences (flagged for triage). Pairing alone does not say two records agree.

## Open points for you (M2)

- The threshold sits at the grid floor (0.50) for every alpha: on v0 data the limit does not bind.
  Decide the grid, and whether to use fixed-sequence testing instead of the Bonferroni split.
- `rank_in_theirs` (from the hand-written pre-score) carries most of the gain. Try an ablation without it.
- Confirm or reject the change from pair-level to match-level certification (section 4.4 wording).
- Add the transformer cross-encoder comparison and the triage classifier.
