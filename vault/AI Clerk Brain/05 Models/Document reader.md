---
tags:
  - models
  - mvp
---
Reads PDFs and emails. A layout-aware transformer plus OCR pulls out the fields (price, quantity, dates, accounts) and gives each field a confidence score.

- Low-confidence fields go to a person.
- It is tested on [[Held-out layouts]], never on layouts seen in training.

Public yardsticks for it are in [[Public datasets]].

Function: [[2 Understand]]. Compared with [[Baselines]]. Up: [[Models]].
