# 10. Edge cases and simulations, how different we are from the market, and is it practical?

**Harsh asked:** what edge cases and simulations does it need to make it work at an level where making an error is not an option. how much of ur protptype is diddrent than what avalable things are there ion the market . and all the related services providers . and is a a practical. uild and if yes then how

**Claude answered** (market facts are from public search results on 24 November 2026; the percentages are vendor claims, not independent measurements):

Zero errors is not achievable for any system, human or AI: even Clearstream saw 5.2% of instructions fail in 2025. What we can build is a system with **no silent errors**. It may say "not sure", but it never acts on a doubtful result without a person. On your other two questions: most of our features already exist in commercial products, and the build is practical as a course prototype but not as a bank-ready product.

## 1. Edge cases and simulations

Four rules make "no silent errors" possible:
- The AI never approves, books or sends anything.
- Anything uncertain goes to a person.
- Every number comes from code and is checked twice.
- Every step is logged and can be replayed.

**Edge cases the simulator must be able to switch on:**

| Area | Edge cases | Safe behaviour |
|---|---|---|
| Documents | Amended or cancelled confirmation; two trades in one PDF; rotated or poor scans; 1,000.50 vs 1.000,50; 03/04 meaning March or April; a field missing or shown twice with different values | Flag as unreadable or ambiguous, never guess |
| Matching | One order split into many fills; partial fills; two real trades that look identical; rounding vs a truly wrong price; fees included or not; the broker's "sell" is our "buy"; ISIN vs ticker | "Not sure" unless the totals reconcile exactly |
| Dates and money | Holidays that differ by market; time zones; T+1 and T+2 markets mixed; EUR/USD vs USD/EUR; an extra zero | Calendar and sanity checks in code |
| Lifecycle | Trade amended after it matched; share split between trade and settlement; our record arrives after the confirmation | Re-open the match and label it a timing break |
| SSI and fraud | Bank details changed by email just before a large payment; a new account never seen before; look-alike counterparty name | Always goes to a person, never auto-accepted |
| AI behaviour | Confident but wrong; a new broker layout; the LLM invents a reference; hidden instructions inside an email; a person approving without reading | Validate every LLM output against the source; random spot-checks |
| System | Same file sent twice; half a file; files out of order; crash mid-run | Detect duplicates; processing must be safely repeatable |

**Simulations to run, each with at least 100 random seeds, reporting the worst case:**
1. Normal day
2. Volume spike of 3 to 5 times normal
3. A broker changes its layout overnight
4. Late, missing or duplicate file
5. Breaks found two hours before the cut-off
6. Corporate-action day
7. Holiday and time-zone mix
8. Planted SSI fraud
9. Hostile documents
10. AI switched off (must fall back to a manual queue)
11. Shadow run (AI answers compared with human answers)
12. Replay of all past days after every code change

The pass rule is the same for all twelve: zero wrong auto-matches, and nothing dropped without a trace.

## 2. How different we are from the market

Most of what we planned already exists:

| Our component | Who already does it | Different? |
|---|---|---|
| Reading confirmations | Xceptor sells a ready-made agent that pulls trade data out of confirmation PDFs and emails with no templates | No |
| Matching | DTCC's CTM already matches trades centrally and automates confirmation across asset classes; Duco and SmartStream reconcile | No |
| Triage and investigation agents | SmartStream's September 2026 release lets AI agents close reconciliation exceptions on their own; Duco's agents investigate breaks and propose root causes; Broadridge's OpsGPT has a fails-research agent for root causes | No |
| Fail forecaster | Clearstream offers a settlement prediction tool; AccessFintech uses predictive analysis before settlement and claims a 30% cut in fails for Citi and J.P. Morgan | No |
| Chasing counterparties | Taskize offers shared workspaces instead of email and advertises a 70% drop in resolution time | No |
| SSI data | DTCC runs ALERT, the largest shared SSI database | Partly: I found no public product that flags SSI changes as fraud risk |
| People-based service | eClerx, plus other outsourcers I did not check today | Different model |

**What is different, as far as public information shows:**
1. **A stated error limit and no autonomy.** Vendors are moving toward agents that resolve breaks themselves. We go the other way: a measured cap on wrong matches, with a person on every action.
2. **Small and mid-size firms.** Smaller, less automated firms carry the worst of the manual-exception problem, per Swift, and cost kept smaller US firms from automating before T+1. A cheap tool that runs on the firm's own machines targets firms the big platforms do not serve well.
3. **An open test bench.** The 76%, 70% and 30% figures are all vendor claims. A public simulator with a locked test set and baselines is something others can check.

"Not found publicly" does not mean it does not exist. The safe line for the Dean is: *"a smaller, open, safer version of what the industry leaders are building, for the firms they don't reach"*. Do not claim that nobody does this.

## 3. Is it a practical build?

- **As a course prototype on simulated data: yes.**
- **As a bank-ready product: no, not from this project alone.** That needs real data, connections to SWIFT, FIX and custodians, security certification, independent model validation and pilot customers.

**How to build it, with the safety net first:**
1. Build the simulator with every edge case above as a switch.
2. Lock a test set, and add an automatic scorecard that runs on every code change.
3. Build the whole pipeline with plain rules and no AI. This is the baseline.
4. Add AI one piece at a time. Each piece must beat the baseline and break no edge-case test.
5. Build the approval screen and audit trail.
6. Run the 12 simulations, fix what fails, and repeat.
7. Run the clerk test and get the practitioner review.

If time runs short, the Reader, Matcher, triage, approval screen and test bench come first; everything else can be cut.

The rename away from "E-Clerk" is still open, given how close it is to eClerx.
