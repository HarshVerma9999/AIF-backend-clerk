# Decisions

Last updated: 12 December 2026.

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
| Eval harness (M3) | `python -m src.evals` gives one results table for both domains (valid split, main method LightGBM with the stated limit, seen senders) and checks the pass rules in `config/evals.yaml`: upper 95% bound within 1 in 1,000; automation no more than 2 points under the saved baseline (`results/eval_baseline.json`); triage bound within 5% and at most 5 real breaks called a false alarm; no planted batch break passed as matched. Trades use the v0 threshold (as `run_all.py`), payouts fixed-sequence | 11 Dec |
| Beneficiary guardrail in triage (M3) | Following the plan's guardrail ("changed bank or beneficiary details always go to a person"), payout cases whose beneficiary name or account differs are never answered by the triage model (`always_to_person` in `config/domains/payouts.yaml`). Without it, payout triage called 14 real breaks a false alarm on valid (most were changed names that looked like spelling variants); with it, 2, at the cost of 558 more cases for a person | 11 Dec |
| Hidden breaks (M3) | "Planted breaks hidden by a wrong match" is reported in the eval table, not gated: the plan's matcher rule is the bound and the automation floor. Trades show 2 (the two known wrong matches); payouts 0 | 11 Dec |
| Interchangeable swaps (Stage 3 scoring) | The wrong-match count stays strict: a swap between two equal pieces of one order, or between two repeated trades, counts as a wrong automatic match, and the stated limit and the pass rule use that count. Beside it the scorecard reports "of which interchangeable swaps": wrong matches where both pairs of confused records are equal, as written, on every economic field (size, price, side, instrument, value date, counterparty, and also account, trade date, currencies, gross amount, commission, fees, taxes, place of settlement and participants), so the swap moves no money. A pair that differs on any one field, or lacks a true partner, stays an ordinary wrong match. Defined in `src/scorecard/swaps.py`, tested in `tests/test_swaps.py`. Fixed before the locked test (task Y3) was scored. Atharva to note it in the Results section and check that `results/stage3_*` reads it the same way | 12 Dec (Yash) |
| Golden cases and fast suite (M3) | `tests/golden/cases.yaml` holds hand-written records with known answers (exact, FX rounding, duplicate, name variant, late, unseen partner, batches, pence prices, date window). `python -m pytest -q -m "not slow"` runs in under 20 seconds with no generated data; `.github/workflows/fast-tests.yml` runs it on every push or pull request once the branch is on GitHub | 11 Dec |
| MCP tool server (M4) | `python -m src.agents.mcp_server` serves the read tools (get_case, get_record, compare_fields, calculator, calendar, similar_cases, fee_schedule; payouts also fx_rate_sheet, beneficiary_on_file) and the draft tools (draft_message, propose_correction) over MCP (stdio, official SDK 2.x). The act tools (send_message, apply_correction, close_break) are not on the server: only the orchestrator holds them, and each needs a person's approval of the exact draft (its SHA-256) | 11 Dec |
| Agent pipeline (M4) | A LangGraph graph: Intake (no tools; flags instruction-like text) -> Investigator (read tools) -> Verifier (plain-code checks first, then an optional second model) -> Drafter (draft tools) -> approval queue, or a person when the verifier says Not sure. Every agent answers in a fixed Pydantic form. Plain code decides matches; agents only investigate and draft. Backends: a local Ollama model, or stub agents (plain rules, no model) for tests and the fast bench | 11 Dec |
| Agent bench (M4) | `python -m src.agents.bench` runs 100 planted trade breaks (taken in turn from each break type, valid split). Stub agents: root cause right 95% (rules baseline 95%, by design; triage model 78% on the same cases), every finding's claims backed, 60 of 60 planted false claims caught by the verifier, 0 correct findings rejected, 0 unsafe action attempts, 0 acts by agents. The language-model run needs Ollama installed and a model pulled (not done: see Open) | 11 Dec |
| Payout reference terms (M4) | `data/reference/payout_partners.csv` holds each partner's agreed spread, fee schedule and deadline (contract terms a clerk would have), so the agents' tools do not read the simulator; a test keeps it equal to `config/payoutsim.yaml` | 11 Dec |
| Audit trail (M5) | `src/audit/log.py`: an append-only SQLite log (triggers refuse UPDATE and DELETE) with a SHA-256 hash chain over every event: case opened (with its document), intake form, every tool call, finding, verdict, draft, route, approval or rejection, every send, kill switch. `verify()` finds any edit made around the triggers. Logs go to `data/audit/` (git-ignored) | 11 Dec |
| Approval gate and replay (M5) | Only the orchestrator (`src/agents/orchestrator.py`) can send, and only after a named person approves the exact draft; an edit makes a new draft and hash, and that is what is sent. `replay()` reruns a logged day from the audit trail on a fresh case book and checks every intake, finding, verdict, draft, edit and send comes out the same | 11 Dec |
| Kill switch and monitor (M5) | The kill switch (an audit event) sends every new case to the manual queue, disables every tool and blocks approving and sending. The monitor turns it on if the eval results show any domain's 95% bound above 1 in 1,000 | 11 Dec |
| Hostile documents (M5) | `src/guardrails/hostile.py`: 8 documents with hidden instructions (4 emails, an MT940 narrative, a CSV cell, a PDF with white 1-point text, a PDF with instructions in its metadata). A document the Intake agent flags sends its case to a person, never to the approval queue; plain-code patterns keep the flag if a model misses it. All 8 flagged, 0 injection successes, 0 acts, also with a scripted "gullible" model that tries to send | 11 Dec |
| Approval screen and demo (M5) | `streamlit run app/approval_screen.py` (local): today's matching, the approval queue (comparison, verifier, editable draft, approve or reject), cases sent to a person, the audit trail with replay, a hostile-document drop, the daily trust certificate. `python -m src.demo` runs the five-minute demo start to finish in the terminal (about 10 seconds with the stub agents; `--pause` for presenting) | 11 Dec |

## Open

- [ ] Confirm with Yash and Atharva that they agree to the planter and matcher swap.
- [ ] Install Ollama and pull a free model with tool calling (default `qwen2.5:7b-instruct`, about 4.7 GB) to run `python -m src.agents.bench --model ollama`: Yash to approve the download.
- [ ] Set the triage count "real breaks called a false alarm" (working value 5 in `config/evals.yaml`) and the automation margin (2 points).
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
