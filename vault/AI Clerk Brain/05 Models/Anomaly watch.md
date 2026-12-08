---
tags:
  - models
---
Flags records that look wrong before they are matched: an extra zero, a price far from the market at that time, a duplicate booking.

- #mvp: simple rules
- #v1: a trained model
- Uses [[Market prices]] for the off-market check

Its named tests come from real incidents ([[Named incident tests]]).

Runs inside the [[Sentinel]]. Part of [[Predict and prevent]]. Up: [[Models]].
