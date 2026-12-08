---
tags:
  - data
---
Used for three small jobs. Is this trade price far from the market at that time? What is this break worth in one currency? Was a swap charged at the right rate?

- Prototype, free: Frankfurter gives daily reference rates with no key. Binance public streams give real-time crypto prices with no key, which is good for showing true streaming.
- Prototype, for FX price checks: one-minute bars exported from our own MT5 demo account ([[MT5 demo steps]]).
- Free plans of most data vendors are for testing only ([[Data licence caution]]).
- In production the broker's own platform already has the prices ([[Bring your own data]]).
- A one-minute price is enough for these checks. We do not need tick data.

Used by [[Anomaly watch]]. Up: [[Live data]].
