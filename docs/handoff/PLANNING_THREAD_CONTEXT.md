# Context from the planning thread

Written 12 December 2026. The planning, the code review and the first sandbox run were done in one long chat on Harsh's Claude plan. A Claude Code session starts with none of that. This file carries over what the work now depends on.

**Harsh's Claude: read all of this before your first task.** Other members' Claude: read only the sections your task card names.

Everything here was checked by running code unless it says otherwise. Every result is on simulated data.

## 1. What was reviewed and what was found (9 December)

Yash's interim branch (the M1 code, results, interim report and decks) was reviewed line by line and rebuilt from scratch. The results reproduced. No data leak was found: record ids were random in the M1 simulator, and shuffling the row order changed almost nothing.

Six points had to be fixed. They are on the branch `fixes/review-six-points`, which was never merged and now clashes with `main`.

| # | Finding | Status on `main` today |
|---|---|---|
| 1 | "Matched" only means the two records are the same trade. Nothing compared the fields afterwards, so pairs with a planted break counted as matched | Not fixed. Task A1 |
| 2 | Three sentences said the planter and the matcher had different authors; the first matcher was drafted on Yash's side with an AI tool | Fixed only on the branch. The final report must say it correctly |
| 3 | The stated limit was certified on the model's matches only, not on exact-rule matches. One wrong match came from the exact rules | Not fixed. Task A1 |
| 4 | "The answer to RQ2 is yes" was too strong: the limit never binds on easy data | Wording for the final report. Tasks A4 and H4 |
| 5 | The report had a "Summary"; the rubric asks for an "Abstract" | Task K2 |
| 6 | The tolerance rule was described wrongly; the code only allows a price difference up to 0.5% | Task A4 |

Commits to copy ideas from (do not merge the branch): `ef1f67d` adds `src/matcher/compare.py`, the exact-rule count in the threshold, the break-outcome metrics in `src/scorecard/metrics.py` and two tests. `29e468f` writes the M1 answer key with a fixed line ending so the lock holds on every system.

Other findings that still matter:

- The tests did not test the matcher's own logic.
- Three features (rank among candidates, candidate counts) depend on how many records arrive together. Without them the model made more wrong matches.
- Library versions were not fixed, and one results row moved between machines.

## 2. The sandbox run on the full Stage 3 data (9 December)

The script is `docs/handoff/sandbox_stage3.py`. It is a reviewer's script, not project code: it ran the first matcher from `main` on Stage 3 records. Atharva's task A2 replaces it.

How it ran:

- Data: built from `src/notegen` with the tracked seed, 250,000 parent trades, 609,394 fills on our side. The PDF step was stopped early; only the CSV files were used.
- Hold-outs: drawn at random for the sandbox. They are not the team's hold-outs. They only affect the test split, which was not scored.
- Four parts by date, all inside train and cal: fit (first 70% of training days), calibrate (the rest of train), choose the threshold (first half of cal), validate (second half of cal).
- Threshold: 0.50, the bottom of the grid. On the selection days: 0 wrong in 59,939 automatic matches, bound 0.013%.

Results on the validation part, 61,170 broker records, 1,307 planted breaks:

| Method | Paired automatically | Matched clean | With differences | Wrong matches | Planted breaks passed as clean |
|---|---|---|---|---|---|
| Exact rules only | 90.7% | 89.9% | 0.8% | 0 of 55,493 | 0 |
| Exact + tolerance rules | 97.6% | 96.3% | 1.3% | 0 of 59,703 | 3 |
| Exact + LightGBM, stated limit | 98.7% | 96.6% | 2.1% | 0 of 60,352 | 3 |

The three missed breaks are small price breaks. The field comparison allowed half a penny on price and one penny on gross amount, and after rounding these fell inside both. Task A1 tightens it.

## 3. Why the data is too easy, and what "hard" must change

This is the reason for task H2.

- Both sides carry the same order reference on every fill, so exact rules alone pair 90.7%.
- Both sides carry the same execution time. Execution time carried almost all of the model's gain.
- Record ids line up across the two sides (`I00000001` pairs with `C00000001`). The matcher does not use them, but a future one could cheat.
- Both sides carry the same venue trade id.
- No true look-alikes: no equal-size sibling fills, no repeated trades on the same day, no single broker line for several fills.

On the earlier M1 simulator the same thing showed another way: with every order reference and every execution time removed from the broker files, the model still made zero wrong matches in about 39,000.

What a good result on hard data looks like: plain rules start to make wrong matches or pair far fewer records, the threshold moves above the bottom of its grid, and the wrong-match share stays within 1 in 1,000. If the limit still never binds, that is reported as it is.

## 4. Wrong automatic matches: the question from the class

We were asked how we catch a false positive and had no answer. The design is in `MASTER_INSTRUCTIONS.md`, Section 2b, and task H3 builds it. Points to keep straight:

- The clerk's review of Not sure and Not matched does not cover false positives. A false positive was called Matched, so nobody looks.
- A wrong match usually leaves a trace: it uses up a record that belongs to another trade, so that trade's real partner is left over. That is what the displaced-partner check looks for.
- The audit sample is the only net that gives a measured error rate. To support "at most 1 in 1,000" from a sample alone takes about 3,000 checked matches with none wrong (three divided by the sample size is the rough 95% bound). Say this plainly; it is a running total over days, not one day's work.
- Nothing proves there is never a wrong match. The claim is: a stated limit, measured every day, with a stop when it is exceeded.

## 5. Decisions and facts a fresh session would not know

- The course marks four things equally: proposal, interim report, final report, presentation. The report is marked as a research paper with these headings: Title, Abstract, Introduction, Literature survey, Data, Formulation, Results, Conclusions, References (APA). There are no marks for a product or a business plan. In the presentation, participation by every member is 20 of 100 marks.
- The limit of 1 in 1,000 is our working value. No practitioner has confirmed it.
- The error limit is on the share of automatic matches that are wrong, not on all candidate pairs. The pass rule is "the observed share and its upper bound are within the limit", not "zero wrong".
- Real records: the team was given about 8,000 trade details from Angel One and about 3,000 from Zerodha. They are used for structure only. They carry personal details and never go on GitHub. The Angel One contract note we studied is an Indian index-options note, while the project is EU and UK cash equities.
- The deadline for the whole project is 13 December 2026, 23:59 Dubai time.
- The dashboard is a web app (React front end, FastAPI and SQLite behind it) with a public demo on Vercel. Harsh ruled out Streamlit.
- Do not use the name "E-Clerk" (too close to a real firm). "Counterfoil" is a working name with no trademark check.
- The Dean's rubric document is the school's and is deliberately not in the repo.
- The second domain (UAE exchange-house payouts, pull request #14) was agreed by the team on 11 December. Harsh decided on 12 December that it merges as data only.
- Learning from the clerk's notes was agreed by the team and approved by Dr. Guha. The model learns from the fixed-choice verdict; the free-text note is stored and shown, not fed to the model.
- Competitor facts (outsourcing firms sell people; vendors sell software; none publishes a stated limit that we found) were last checked in November 2026.

## 6. Things already made outside the repo

- An interactive explainer page and a slide deck with speaker notes were built on 9 December from the sandbox numbers above. They are Harsh's, in his Claude account. Task H4 rebuilds the final deck from the final results; do not copy numbers from the old ones.
- A list of sixteen likely questions with answers was prepared for the presentation. The two hardest: "your result looks too good, why?" and "what does the AI add over simple rules?". The honest answers are in Section 3 above.
