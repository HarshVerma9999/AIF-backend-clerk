# Decisions

Last updated: 11 December 2026.

## Decided

| What | Decision | When |
|---|---|---|
| Topic | "Back-office e-clerk in trading" is the officially assigned topic | 23 Nov |
| Asset classes | Cash equities in full, FX lighter. CFD brokers are a later market | 23 Nov |
| Rules and market | EU and UK | 23 Nov |
| Second domain | Add a UAE exchange house's outward remittance payouts (AED to INR, PKR, PHP and EGP) alongside EU and UK, as an invented simulator in `src/payoutsim/`. Agreed by the team | 11 Dec |
| Cost | No paid API for the prototype. Free and local tools only | 23 Nov |
| First platform | MetaTrader 5. Its history report is the first platform format the system reads | 24 Nov |
| Order of work | Shares stay the main story. MT5 demo files are the first real test | 24 Nov |
| Kind of work | A research project marked as a paper: proposal, interim report, final report, presentation | 1 Dec |
| Primary research question | RQ2: matching with a stated error limit. RQ1, RQ3, RQ4 and RQ5 are secondary | 1 Dec |
| What the limit measures | The share of automatic matches that are wrong (not the share of all candidate pairs) | 1 Dec |
| Pass rule for stress tests | The observed share and its upper bound stay within the limit. Not "zero" | 1 Dec |
| Sections | Harsh: Introduction. Krishna: Literature survey and References. Atharva: Formulation. Yash: Data and evaluation design | 1 Dec |
| Planter and matcher | Yash plants the breaks, Atharva writes the matcher | 1 Dec |
| Name | Do not use "E-Clerk". "Counterfoil" is the working name | 25 Nov |
| Safety design | Three answers; a person approves every action; plain code for matching and arithmetic | Throughout |
| Engine and adapters (M2) | `src/matcher/` is one engine for every back office. Each domain's fields, comparisons, blocking keys, tolerance rule and triage flags are in `config/domains/<name>.yaml`; reading, preparing and labels are in `src/domains/<name>.py`. Many-to-one matching (one bank batch against the lines it pays) is part of the engine. Built by Yash on `yash/m2-engine` without waiting for Atharva; Atharva to review | 11 Dec |
| Shared record format (M2) | The payout record format (`PAYOUT_COLUMNS`, `PayoutRecord`) moves from `src/ingest/payouts.py` into `src/common/contracts.py`, beside the trade format, which is unchanged. The matcher API now takes a domain: `Matcher(TRADES)`, `build_cases(..., spec)`, `Triage(features)` | 11 Dec |
| Trade numbers (M2) | The trade results do not move: `run_all.py` and `run_m2.py` on the new engine give the same JSON as the old code on the same laptop, apart from timestamps and run time. The committed `m2_results.json` came from a Mac; its Clopper-Pearson bounds differ from this Windows run only in the 15th-16th significant digit (scipy), every count, share and threshold is the same | 11 Dec |
| Payout threshold method (M2) | The payout domain uses fixed-sequence testing over 0.10-1.00 (the M2 proposal). Bonferroni over 101 thresholds would need about 7,600 model matches in cal_select to certify 1 in 1,000, and the 60-day run has about 3,600. The trade default stays v0 Bonferroni until Atharva decides | 11 Dec |
| Planter and matcher, payouts | The payout planter and the payout adapter were both written in Yash's sessions with Claude Code, so the planter-matcher split does not hold for payouts as it does for trades. What still holds: the payout hold-outs were picked at random and never shown, they sit only in the locked test split, and the matcher side never imports the generator or opens the key (tests). Say so in the report | 11 Dec |

## Open

- [ ] Confirm with Yash and Atharva that they agree to the planter and matcher swap.
- [ ] Atharva to review the engine and adapter split on `yash/m2-engine` (he owns `src/matcher/`), and decide whether trades also move to fixed-sequence thresholds.
- [ ] Confirm the course dates in the milestones (8 Dec, 16 Dec, 11 Jan).
- [ ] Confirm the working error limit (1 in 1,000 automatic matches) with a practitioner.
- [ ] Ask the back-office contact to review the list of break types, and whether he can share header rows of his daily files.
- [ ] Trademark and domain check on the product name.
- [ ] Check the school's policy on declaring AI tools and on who owns course work. (Not legal advice; ask the school.)
- [ ] Use the terminal look in `design/` for the course demo, or something simpler?
- [ ] Update the approval deck and the one-page explainer? They still say "E-Clerk" and "simulated data".
- [x] Verify the sources nobody has checked yet: the Deutsche Bank survey numbers, the ECSDA claim and the UK taskforce claim. Done 9 December 2026; the Deutsche Bank figures are ValueExchange/ISSA survey figures (205 firms, September 2026) quoted by Deutsche Bank.

## Parked

A 3-slide deck: (1) the problem and the exact gap, (2) the solution and what is not on the market, (3) future enhancements.

## Ideas noted, not yet in the proposal

- **Earned autonomy.** The AI starts with a person approving everything. After a proven record on one break type it may close that type alone, and it steps back down if errors rise. It is in the Dean deck and in the blueprint, and is not a research question in the proposal.
- **Questions for an industry practitioner.** A list was prepared for the eClerx guest talk on 7 December (how autonomy is earned, which error clients punish more, how confidence scores are checked). Any answers that were recorded can be cited as personal communication.
