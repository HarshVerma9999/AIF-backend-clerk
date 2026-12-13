# Conclusions

## What we found

The project asked whether a back-office clerk could be automated without hiding breaks. On simulated EU and UK cash-equity trades, the prototype never made a wrong automatic match on the validation days, on any of the three difficulty profiles. It also showed a less comfortable fact.

**A limit as strict as 1 in 1,000 cannot be shown to hold on a few hundred matches.** Even with no wrong match at all, the exact bound needs about three thousand checked automatic matches before it falls below 0.1%. With the calibration data we had, the honest system therefore matched only what exact rules could match, and sent everything else to a person. This is the behaviour the design asked for. A system that matched more would have been claiming a safety it could not prove.

For RQ2, the answer on this data is:

- *Kept the wrong share below the limit:* yes.
- *Fewer cases to people than exact rules:* not yet.

Three things would change the second answer:

- more calibration days;
- a looser limit agreed with the business, such as 1 in 100 with more data;
- the clerk's own verdicts on Not sure cases, fed back through the guarded learning rounds (Section 4).

## How do we catch a wrong automatic match?

This was the question asked in class. Our answer has two parts.

**Prevention:**
- the stated limit with an exact bound;
- the doubt rule;
- sending any unseen broker to a person.

**Detection after the match** (designed, but the experiment was not finished):
- a daily random audit sample with its own exact bound, which stops automatic matching when the bound passes the limit;
- a check of leftover records against matches already made, because a wrong match usually leaves the true partner over;
- an independent second opinion.

Around both parts, nothing leaves the system without a named person's approval, and every step is in a hash-chained audit trail that shows whether any row was changed.

## Limitations

- All results are on simulated data. No real platform file was read, so we cannot say how far the numbers carry over to real broker files.
- The validation days are small: a few hundred confirmations per profile, and only a handful of break cases for triage.
- The investigation agents were rule-based stand-ins. The planned local-model run and the stress scenarios were not finished.
- The safety-net experiment and the learning curve have no results yet.

## Future work

- Run the safety-net experiment on all three profiles.
- Collect calibration data large enough to certify the limit.
- Feed the clerk's verdicts back through the learning rounds.
- Repeat the investigation benchmark with a local model.
- Read real MetaTrader 5 history reports, reporting those results apart from the simulated ones.

The dashboard, the audit trail and the approval gate are already in place for this work.
