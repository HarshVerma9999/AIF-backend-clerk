"""The safety net (task H3): three nets that look for wrong automatic matches after they are made.

Owner: Harsh Verma.

A wrong automatic match is the one error no clerk sees, because the system said Matched. Each net
sends some automatic matches back to a person:

  audit.py      Net 1, the audit sample: a random share of each day's automatic matches, plus the
                lowest-scoring model matches. The random part gives a measured share of wrong
                matches with an exact upper bound, and an alarm.
  displaced.py  Net 2, the displaced-partner check: a leftover record that fits an already-matched
                record as well as or better than its current partner reopens that match.
  second.py     Net 3, the second opinion: plain rules that never read the model's score.

Plain code only. Nothing here imports src.matcher: the nets read the files it wrote
(MASTER_INSTRUCTIONS 4b) and the records through src.ingest.readers, which never opens the key.
experiment.py measures the nets; its "person" is passed in (the simulated clerk, task Y2).
"""
