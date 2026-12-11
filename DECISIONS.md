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

## Open

- [ ] Confirm with Yash and Atharva that they agree to the planter and matcher swap.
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
