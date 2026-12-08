---
tags:
  - data
  - mvp
---
The industry already has words for what went wrong. The MT548 settlement status message carries a reason code. We use these codes as labels on our [[Planted breaks]].

Unmatched:
- **DQUA**: the quantity differs
- **DDAT**: the settlement date differs
- **DSEC**: the instrument differs
- **CMIS**: no matching instruction was found

Failing:
- **LACK**: not enough securities
- **MONY**: not enough money

They sit beside our own [[Break types]] and feed the [[Break classifier]]. Related: [[Settlement fail]]. Up: [[File formats]].
