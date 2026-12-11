# Code (milestone M1, interim report)

One command rebuilds every number and chart in the interim report:

```
pip install pandas numpy scipy scikit-learn lightgbm rapidfuzz pydantic matplotlib
python run_all.py          # about 2 minutes on a laptop
python -m pytest -q        # all checks
python run_payouts.py      # payout domain on the same engine (after python -m src.payoutsim --run eval)
python -m src.evals        # one table for both domains + the pass rules (exits 1 if a rule fails)
python -m pytest -q -m "not slow"   # the fast suite (no generated data needed)
python -m src.agents.bench # 100 planted breaks through the agent pipeline (stub agents; --model ollama for a local model)
python -m src.agents.mcp_server    # the MCP tool server (stdio)
python -m src.guardrails.hostile   # hostile documents: flagged, nothing happens
python -m src.demo [--pause]       # the five-minute demo, start to finish
streamlit run app/approval_screen.py   # the local approval screen
```

On a Mac use `python3`. Output: `results/interim_results.json`, `results/results_tables.md`,
`results/figures/`. The simulated data (about 130 MB) is rebuilt from fixed seeds into
`data/sim/`, which Git ignores. Only the lock file for the test set is kept in Git.

## Who owns what (one folder each, so merges never clash)

| Folder | Owner | What it does |
|---|---|---|
| `common/` | shared | The record format every module speaks, calendars, exact statistics |
| `simulator/` | Yash | Trade World Simulator, break planter, file writers, splits, locked test set |
| `ingest/` | Yash | Readers for FIX 4.4 (checksummed), CSV_A, CSV_B and our blotter |
| `scorecard/` | Yash | The only door to the answer key; metrics; charts |
| `payoutsim/` | Yash | Second domain (UAE exchange-house payouts): our transfer ledger, four partner report layouts, MT940 settlement statements, break planter, checks. `python -m src.payoutsim --run trial`; readers in `ingest/payouts.py` |
| `matcher/` | Atharva | The engine, the same for every domain: exact rules, blocking, generic pair features, LightGBM and logistic regression, calibration, stated-limit threshold, many-to-one batches, triage. Field names come only from `config/domains/<name>.yaml` (M2). v0 drafted with Claude Code: see `matcher/BRIEF.md` |
| `evals/` | Yash | The eval harness and regression gates (M3): `python -m src.evals`, rules in `config/evals.yaml` |
| `agents/` | Yash | MCP tool server, the LangGraph agent pipeline (Intake, Investigator, Verifier, Drafter), stub and Ollama backends, the agent bench (M4) |
| `audit/` | Yash | Append-only, hash-chained audit log (M5) |
| `guardrails/` | Yash | Hostile-document set and the injection test (M5) |
| `domains/` | shared | One adapter per back office: `trades.py` (M1 data) and `payouts.py` (UAE payouts). Reading, preparing, labels through the scorecard, the plain-rules triage baseline |

Rules the code enforces: the matcher never reads the answer key (tests check the source),
validation and test labels are refused to training code, and the test set refuses to be
scored unless its checksums still match `data/locked_test_lock.json`.

## What is real and what is simulated

Real: UK bank holidays (GOV.UK file), TARGET2 closing days, T+2 settlement, the FIX 4.4 format
with body length and checksum, ISIN check digits, the pence (GBX) convention, MT548 reason codes
DQUA / DDAT / CMIS on the planted breaks. Simulated: every trade, instrument, price, broker and
account. No real firm names. All results are on simulated data until the MT5 demo files arrive.
