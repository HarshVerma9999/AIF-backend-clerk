# Data

No firm publishes its trade breaks, and the public datasets we found contain only made-up ones. Trade confirmations carry client names, accounts and positions, which are confidential and often personal data. So the practice data in this project is **simulated**, with an answer key, and every result measured on it is a result on simulated data.

## Real records and public facts

We were given about 8,000 trade details from Angel One and about 3,000 from Zerodha. We used them to study structure only. They carry personal details, so they are kept off GitHub, and no result in this report was measured on them. The Angel One contract note we studied is for Indian index options, while this project covers EU and UK cash equities, so these records are a weak guide to our market.

The simulator takes these public facts into the data: UK bank holidays (GOV.UK), euro-market closing days (ECB TARGET), UK Stamp Duty Reserve Tax at 0.5% on purchases of UK shares, the UK levy of GBP 1.50 on trades in UK shares above GBP 10,000, and settlement two days after trading (T+2), moving to one day (T+1) for trades from 11 October 2027. Everything else is invented: firm and client names, accounts, instrument codes and names, and prices, which follow a random walk from a plausible starting level.

## How the practice data is built

The generator creates parent trades in cash equities on three venues (XLON, XPAR, XETR), in pounds and euros, filled in one to eight pieces. It writes our own records and, for each of eight invented counterparties, their records and confirmation notes, with a sample of the notes also as PDF files in six layouts. The matcher reads the CSV files. The full set has 250,000 parent trades over 250 UK trading days, plus a separate set of 10,000 around the move to T+1. A fixed random seed rebuilds the same files byte for byte.

The six sets built for the final results are below. The counts come from each set's files and from the check report the generator writes with it. The checks cover, among other things, the answer key, the planted breaks, the PDF notes and a same-seed rebuild.

| Set | Profile | Parent trades | Our records | Counterparty records | Confirmation notes | PDF notes | Data checks passed |
|---|---|---:|---:|---:|---:|---:|---|
| Full, hard | hard | 250,000 | 608,936 | 609,703 | 231,180 | 5,000 | 52 of 52 |
| Full, medium | medium | 250,000 | 609,021 | 609,805 | 240,753 | 5,000 | 52 of 52 |
| Full, easy | easy | 250,000 | 609,268 | 610,073 | 245,341 | 5,000 | 34 of 35 |
| T+1 slice, hard | hard | 10,000 | 24,170 | 24,228 | 9,299 | 500 | 52 of 52 |
| T+1 slice, medium | medium | 10,000 | 24,333 | 24,411 | 9,707 | 500 | 52 of 52 |
| T+1 slice, easy | easy | 10,000 | 24,288 | 24,329 | 9,911 | 500 | 35 of 35 |

The easy sets have fewer checks because the checks on the medium and hard switches do not apply to them. The main results use the full hard set. Split by date, it has 366,130 of our records and 366,463 of the counterparty's on the training days, 121,176 and 121,385 on the calibration days, and 121,630 and 121,855 on the test days. 12,595 of its 250,000 parent trades (5.0%) carry a planted break. We do not give the count per break type: one type is planted only on the test days, so the counts would show which type is held out.

## Breaks and harmless differences

A break is planted in 5% of parent trades. The rate and the mix are our choice, not measured from any firm.

| Break type | What differs | Weight in the mix |
|---|---|---|
| Price | The two sides show different prices, including pence read as pounds | 20% |
| Quantity | Different number of shares | 15% |
| Fee | A commission or other charge differs | 15% |
| Date | Trade date or settlement date differs | 15% |
| Account | Wrong account or settlement instruction | 15% |
| Missing | One side has no record of the trade | 10% |
| Duplicate | The same trade appears twice | 10% |

Clean pairs also differ in harmless ways, which a matcher must not report as breaks: prices printed in pence, prices rounded to fewer decimals, optional items left out, and a one-penny rounding gap on a note total.

## Difficulty profiles

In the first version of the data, both sides of a true pair carried the same venue trade id, order reference with fill number, execution time and settlement reference. Any one of these finds the partner, so plain rules could pair most records without really comparing them. We keep that data as the **easy** profile and add **medium** and **hard** profiles that take this help away. The rates are our choice, not measured from any firm.

| Switch | Medium | Hard |
|---|---|---|
| Record ids shuffled, so the two sides no longer line up | Yes | Yes |
| Venue trade id blank on the counterparty's record | 30% | 70% |
| Order reference missing / mistyped by one keying mistake (share of orders) | 15% / 5% | 40% / 10% |
| Fill number blank, and the counterparty's own settlement reference | 30% | 70% |
| Execution and order times moved | 30%, up to 60 seconds | 60%, up to 5 minutes |
| Times cut to the minute, or given in local clock time | One layout, one counterparty | Two layouts, three counterparties |
| Multi-fill orders filled in equal pieces at one price | 5% | 15% |
| Trades repeated on the same day (same share, side, quantity and account) | 2% | 6% |
| Price breaks of only one or two ticks | 30% of Price breaks | 60% of Price breaks |
| Quantity breaks with two digits swapped | Up to 25% of Quantity breaks | Up to 50% of Quantity breaks |

The first six rows are more harmless differences: the pair is still the same trade, and the answer key lists each one on the record it touched. The equal pieces and repeated trades are look-alikes, true trades that are hard to tell apart. A matcher that swaps two look-alikes has made a wrong automatic match, and it counts as one. Beside that count we report how many of the wrong matches were interchangeable swaps: the confused records are equal on every field that moves money (size, price, side, instrument, value date, counterparty, account, amounts and fees), so the swap moves no money. We fixed this rule on 12 December, before the locked test was scored. On medium and hard a Price break is always large enough to change the printed price and the gross amount, so no break is hidden by the counterparty's rounding. The easy profile is kept exactly as it was, so a few of its Price breaks show only in the gross amount, not in the printed price. This is why the full easy set passes 34 of its 35 data checks: the check "every planted break changed the field the key names" finds 4 Price breaks where the counterparty's printed rounding hides the price change. We keep these 4 as they are rather than rebuild the set, because easy is used only in the stress test and should stay the data the Stage 3 data report described. They are still scored as breaks: if the matcher passes one as clean, it counts against the matcher. The stress result file for easy lists the failed check (`data_checks_failed`), and the locked-test script refuses to score any hard set that fails a check. A planned switch where one counterparty line confirms several of our fills was not built. The main results use the hard profile; the stress test also uses medium and easy.

## Splits, hold-outs and the answer key

The trading days are split by date into training (60%), calibration (20%) and test (20%). The test days are scored once, after the matcher is frozen. Some layouts, some counterparties and one whole break type appear only in testing. The person who writes the break planter chooses them, keeps them out of the repository and does not tell the person who writes the matcher.

The answer key is written apart from the data, and only the scorecard code may open it. It gives labels for training and calibration days and refuses the test days until the one final run. Tests check that the matcher does not import the generator. The result file of the final run records the frozen version of the matcher it scored.

## The simulated clerk

The safety checks and the learning experiment need a person's verdict on thousands of cases. A simulated clerk gives the verdict a careful clerk would give by looking it up in the answer key, on training and calibration days only, and can be told to be wrong on a chosen share of cases. Its verdicts are stored as "simulated", apart from any real person's. Its mistakes are random, while a real clerk's mistakes would gather on the hard cases.

## What the simulator cannot show

- How often breaks really happen, or which kinds are most common.
- The mess of real documents: scans, free-text emails, and formats we did not think of.
- How a real broker's systems behave over months, or what happens after settlement fails.
- Whether the files and break types look realistic to a practitioner. No practitioner has reviewed them.
- Anything about markets outside EU and UK cash equities.
