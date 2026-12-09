# Stage 3 practice data: full run report

*AI Back-Office Clerk · AI in Finance (MAIB AI 217) · Data and evaluation design · 9 December 2026*

| | |
|---|---|
| **Prepared by** | Yash Petkar (data and evaluation design), drafted with Claude Code |
| **Tracks** | GitHub issue #6 (full Stage 3 run and hand-over to the matcher) |
| **Data type** | Simulated (made-up) trades only. Not a result of the matcher. Not real files. |
| **Hold-outs** | Set in a git-ignored file. Their values are not in this report (CLAUDE.md rule 8). |

## 1. Summary in plain words

- We generated **250,000 made-up parent trades** over 250 UK trading days (2025-12-12 to 2026-12-08), with both sides of each trade, contract notes and 5,000 PDF notes.
- A further **10,000-trade slice** covers the UK move to T+1 settlement (2027-09-27 to 2027-10-22).
- Each run is tested by 33 automatic checks. The T+1 slice passes **33 of 33**. The main run passes **31 of 33**.
- One failure is a mistake in the check itself, not in the data. Redone correctly, the check passes.
- The other failure is real but small: **4 of 12,616** planted breaks (0.03%) were hidden by the counterparty's price rounding, so the answer key names a field that looks unchanged.
- Next: fix both, re-run the data (about three hours), confirm every check passes, then share the data with the matcher without the answer key.

## 2. What the data is

The generator (src/notegen) builds a world of invented firms, instruments and accounts, then writes two views of the same trades: our internal books and the counterparty's records. Every firm, person, account, ISIN, LEI and BIC-style code is invented, and prices are a random walk, not market data.

*Table 1. Size of the run. Times include rebuilding every file a second time to prove the same seed gives the same bytes.*

| Item | Main run | T+1 slice |
|---|---|---|
| Seed | 20261209 | 20261209 (+1000 inside the generator) |
| Trade dates | 2025-12-12 to 2026-12-08 | 2027-09-27 to 2027-10-22 |
| Parent trades | 250,000 | 10,000 |
| Internal fill rows | 609,268 | 24,288 |
| Counterparty fill rows | 610,073 | 24,329 |
| Contract notes | 245,341 | 9,911 |
| PDF notes rendered | 5,000 | 500 |
| Files written | 5,006 | 506 |
| Size on disk | 549 MB | 23 MB |
| Build and check time | 3.0 hours | 4 minutes |

- **Markets:** XLON, XPAR, XETR (London, Paris, Frankfurt); currencies GBP and EUR; 50 invented shares per venue.
- **Trades:** each parent trade has 1 to 8 fills (mean 2.44, max 8). UK buys carry 0.5% SDRT; UK trades above GBP 10,000 carry the GBP 1.50 PTM levy.
- **Counterparties:** 8 invented brokers (CP01 to CP08), each with its own account format, price decimals and pence or pounds pricing. Notes are drawn in six PDF layouts (L1 to L6).
- **Breaks:** 5% of parent trades get one planted break (seen: 5.05%, 12,616 trades). Seven types, weighted Price 20%, Quantity 15%, Fee 15%, Date 15%, Account 15%, Missing 10%, Duplicate 10%.
- **Harmless differences** on clean pairs: pence against pounds, price rounding to the counterparty's decimals, omitted optional fields, and a 1-penny or 1-cent gap on some note totals. The matcher must not call these breaks.
- **Splits by trade date:** train 60%, cal 20%, test 20%. The held-out break type, layouts and counterparties appear only in the test part.

## 3. How the data was checked

Every run ends with 33 automatic checks in eight groups. They recompute the arithmetic from scratch, test every date against the UK and TARGET calendars, read every PDF back and compare it with the CSV, confirm the hold-outs stay in their part, confirm no answer-key column leaks into the data files, and rebuild the whole run to prove it is byte-identical.

*Table 2. Every check, as written by the run. Details that would reveal the hold-outs are withheld.*

| Group | Check | Main (250,000) | T+1 slice | Detail (main run) |
|---|---|---|---|---|
| Schema | all columns present | Pass | Pass |  |
| Schema | ISINs well formed with valid check digit | Pass | Pass | 150 ISINs |
| Schema | LEIs valid (ISO 17442 MOD 97-10) | Pass | Pass | 9 LEIs |
| Schema | MICs in scope (XLON, XPAR, XETR; no XOFF) | Pass | Pass |  |
| Schema | currencies EUR and GBP only | Pass | Pass | EUR,GBP |
| Schema | BIC-style codes are 8 or 11 characters | Pass | Pass |  |
| Arithmetic | internal consideration = qty x price, half up, buys negative | Pass | Pass |  |
| Arithmetic | internal SDRT = 0.5% of purchase consideration (GB buys only) | Pass | Pass |  |
| Arithmetic | PTM levy GBP 1.50 per UK trade above GBP 10,000 | Pass | Pass | 0 wrong |
| Arithmetic | counterparty consideration = qty x printed price (within the printed rounding) | Pass | Pass | 0 wrong |
| Arithmetic | note totals = sum of lines; net = gross - commission - fees - tax - levy | Pass | Pass | 0 wrong of 245341 |
| Arithmetic | note levy = recomputed PTM levy (notes without a planted break) | Pass | Pass | 0 wrong |
| Arithmetic | 1-minor-unit note gaps appear only where the key says note_rounding | Pass | Pass | 7282 notes with a gap |
| Dates | every internal trade date is a trading day at its venue | Pass | Pass | 0 wrong |
| Dates | settlement date = trade date + cycle on the venue's calendar | Pass | Pass | 0 wrong dates, 0 wrong cycle labels |
| Dates | Stage 2 worked examples (23 Dec 2026 UK/EU; 8 and 11 Oct 2027) | Pass | Pass |  |
| Dates | note issue date = trade date or the next business day | Pass | Pass | 0 wrong |
| Answer key | every record appears in the key exactly once | Pass | Pass |  |
| Answer key | break rate within 4 standard errors of config | Pass | Pass | 0.0505 vs 0.05 (+/-0.0017), 12616 broken trades |
| Answer key | break-type mix within tolerance of config weights | FAIL | Pass | Counts withheld (rule 8). The check's formula is wrong; see 4.1. |
| Answer key | clean pairs differ only by their listed harmless differences | Pass | Pass | 0 of 592640 differ |
| Answer key | every planted break changed the field the key names | FAIL | Pass | 4 records; see 4.2. |
| Answer key | every Account break changed exactly the named field | Pass | Pass | Counts withheld (rule 8). |
| PDF | 5000 PDFs read back: note id, quantities, prices, considerations and net match the CSV | Pass | Pass | 0 mismatched |
| PDF | every layout L1-L6 rendered at least once | Pass | Pass | Counts withheld (rule 8). |
| Hold-outs | held-out break type only in the held-out split | Pass | Pass |  |
| Hold-outs | held-out layouts only in the held-out split | Pass | Pass |  |
| Hold-outs | held-out counterparties only in the held-out split | Pass | Pass |  |
| Leakage | no answer-key columns in internal or counterparty files | Pass | Pass |  |
| Volume | parent trades = 250000 | Pass | Pass | 250000 |
| Volume | fills per parent trade between 1 and 8 | Pass | Pass | mean 2.44, max 8 |
| Leakage | same seed rebuilds byte-identical files (SHA-256 of every file) | Pass | Pass | 5006 files |
| Volume | projected size of the full run | Pass | Pass | 609268 internal rows, 610073 counterparty rows, 245341 notes; projected full run (250,000 trades): about 609,268 internal rows, 533 MB of CSV |

## 4. The two failed checks

### 4.1 Break-type mix: the check is wrong, not the data

This check asks whether each break type appears about as often as the config says. It forgets one thing: outside the test part, the generator switches the held-out break type off, so its share moves to the other six types. Those six therefore appear more often than the plain weights predict, and on 250,000 trades the gap is larger than the check's tolerance. The T+1 slice has no such switch (the whole slice counts as held-out), and the 2,000-trade trial is small enough that the gap stayed inside the tolerance.

**Evidence.** Redoing the check with the switch taken into account puts every type within tolerance. The largest gap is **0.37 of the allowed tolerance** (1.00 would be the limit).

**Fix.** One change in src/notegen/checks.py: compute the expected count per part of the data. The data itself does not change.

### 4.2 Price rounding hid 4 breaks: a real labelling slip

A price break moves the counterparty's price by a few ticks of 0.1%. Some counterparties print prices with fewer decimals. On a low-priced share, the rounding can swallow the change completely, so the printed price looks the same as ours. The money total still shows the break, because it was computed from the changed price.

> Illustration (not a record from the data): our price 2.0000, planted price 1.9960. A counterparty that prints two decimals shows 2.00, which looks the same. For 50 shares, the totals are 100.00 and 99.80, so only the total shows the 20 pence break.

**Evidence.** The script that builds this report re-reads the data and finds exactly 4 such records, the same 4 the check flagged: 0.03% of 12,616 broken trades.

**Why it matters.** The answer key labels these records as breaks in the price field, but the price field looks unchanged. A scorer would count them as missed even though the only evidence is a few pence in the total. Fixing them before scoring keeps the final numbers fair.

**Fix.** In src/notegen/breaks.py: if the printed price would hide the change, move it on by whole ticks until it shows. This uses no extra random draws, so all other records should stay the same; the re-run will confirm it.

## 5. What this means for the evaluation

- Everything here is **simulated data**. Results on it are reported apart from results on real files (rule 7).
- The answer key (key/) stays with the data owner. The matcher gets internal/, counterparty/, pdf/ and manifest.json only, and the Stage 3 reader never opens key/.
- The hold-outs are set and the checks confirm they appear only in the test part. Their values are not written anywhere in git (rule 8).
- The test part is locked: it is scored once, for the final report, and never used for tuning.
- Apart from the two failures, the data passes every check: 592,640 clean pairs differ only by listed harmless differences, all 245,341 note totals add up, and all 5,000 PDFs read back match their CSV rows.

## 6. Next steps

1. Fix the break-mix check (src/notegen/checks.py) and the price-rounding slip (src/notegen/breaks.py).
2. Re-run the full data with the same seed and the reproducibility check (about three hours).
3. Confirm 33 of 33 checks pass on both the main run and the T+1 slice, and rebuild this report.
4. Zip internal/, counterparty/, pdf/ and manifest.json, without key/, for the matcher owner.
5. Score the locked test part once, at the end, for the final report (due 11 January 2027).

## 7. How to reproduce

```
python -m src.notegen --run trial                 # 2,000 trades, all checks, a few minutes
python -m src.notegen --run full --confirm-full   # needs hold-outs in config/notegen.local.yaml
python docs/stage3-data-report/build_stage3_report.py
```

The data is written to data/notegen/ and is git-ignored, because it contains the answer key. config/notegen.local.yaml (the hold-outs) is git-ignored too.

---
*Built by `docs/stage3-data-report/build_stage3_report.py` from the run's checks and manifest. No number in this report is typed by hand.*
