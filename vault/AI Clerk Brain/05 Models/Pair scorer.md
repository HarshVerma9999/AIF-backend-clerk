---
tags:
  - models
  - mvp
---
Scores how likely two records are the same trade. The main model is LightGBM (gradient-boosted trees) on features such as amount difference, date gap and name similarity.

- Exact rules run first. The scorer only sees what the rules could not pair.
- A fuzzy-text step picks likely candidates, so it does not compare everything with everything.
- Its score goes through [[Calibration]] before any decision.

Function: [[3 Match]]. Up: [[Models]].
