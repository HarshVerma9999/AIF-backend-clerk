# Rules for Claude Code (and any AI coding tool) in this repo

You are helping a student team of four build a course prototype. They are not deep technical experts and work on MacBooks. Explain steps simply, one at a time.

## Start here (12 to 13 December 2026)

Read `MASTER_INSTRUCTIONS.md` first and follow its Section 1. It says who does which task in the last two days, which files each member may change, and how branches and pull requests work. Where it and the older notes below disagree about what to build now, it wins. The hard rules below still hold.

## Read these first, in this order

1. `README.md`
2. `proposal/Counterfoil_Proposal_v2.pdf` (the current source of truth)
3. `3-model-and-methodology/README.md`, `2-data/README.md`, `1-literature-survey/README.md`
4. `DECISIONS.md`
5. `vault/AI Clerk Brain/Start Here.md`, then `vault/AI Clerk Brain/For AI coding agents.md`
6. `planning/blueprint/` for more detail on the agents, the tools and the data sources

`planning/` is the history. Where it disagrees with the proposal or the three section pages, the proposal wins.

## Hard rules

1. **Free tools only.** No paid API, no paid service, no hosted model in the prototype. Local models through Ollama.
2. **Build only what is tagged MVP** (in the vault: `#mvp`), unless a person says otherwise. The first target is milestone M1 in `README.md`.
3. **Plain code decides.** Matching, all arithmetic, thresholds, the stated error limit, deadlines and calendars, sending, booking, closing and the audit trail are code or small trained models. Never a language model. See the vault note `What stays plain code`.
4. **A person approves.** Every action that changes anything outside the system goes through the approval gate. The AI never approves, sends or books.
5. **Three answers.** Matched, Not matched, Not sure. When in doubt, the answer is Not sure. A wrong automatic match is the worst error in this product.
6. **No invented results.** Do not make up customers, numbers or test scores. Scores come only from the test bench and the twelve simulations.
7. **Two numbers, kept apart.** Results on simulated data and results on real files are always reported separately.
8. **Hold-outs.** Test on layouts, counterparties and one break type the models never saw in training. The person who writes the break planter is not the person who writes the matcher.
9. **No real firm names on demo screens.** No private data in the repo: no real account numbers, client names, or personal IDs. MT5 report headers carry the account owner's name, so blank it before saving a file here.
10. **When a note and the code disagree, stop and ask a person.** Do not guess.
11. **Use the project's words:** break, case, not sure, approval gate.
12. **Do not change the planning files** in `planning/`, `proposal/`, `decks/`, `design/` and `vault/` unless asked. To change the vault, edit `tools/vault-builder/notes_*.py` and rebuild, so the notes and their source stay the same.

## What is decided

- Asset classes: cash equities in full, FX lighter. Rules and market: EU and UK.
- The primary research question is RQ2: matching with a stated limit on the share of automatic matches that are wrong.
- First platform format to read: the MetaTrader 5 history report.
- Data: real public facts, simulated trades with planted breaks and an answer key, MT5 demo files.
- Who owns what: Harsh the Introduction, Krishna the Literature survey, Atharva the Formulation (the matcher and agents), Yash the Data (the simulator and break planter) and the evaluation design.
- Yash plants the breaks and Atharva writes the matcher. Keep those two pieces of code apart: the matcher must never read the answer key.

## What is NOT decided yet (ask before assuming)

- Whether the course demo uses the terminal look in `design/`.
- The product name. "Counterfoil" is a working name. Do not use "E-Clerk" in new work.
- Where the code will live in this repo. Suggest a `src/` folder and ask.

## Suggested tools (all free)

From the blueprint. Treat as the default, not as fixed:

- Python for everything in the engine
- LangGraph for the agent flow, with a plain Python loop as the fallback
- Ollama for a local language model that supports tool calling
- Pydantic to check every model output against a fixed form
- One MCP tool server for the agents' tools
- SQLite for saved states and the audit record
- scikit-learn, LightGBM, RapidFuzz and SHAP for matching; isotonic regression and conformal prediction for the stated error limit
- A small fine-tuned transformer (Hugging Face) for reading documents, compared with rules and a prompted local model

## Suggested order of work

This is the order from the proposal's plan of work, safety net first:

1. Simulator with every edge case as a switch, built on the real backbone (real instruments, prices, calendars, fail rates).
2. A locked test set and an automatic scorecard that runs on every change.
3. The whole pipeline with plain rules and no AI. This is the baseline.
4. Add AI one piece at a time. Each piece must beat the baseline and break no edge-case test.
5. The approval screen and the audit trail.
6. Run the twelve simulations, fix what fails, repeat.
7. The first real test: read MT5 demo history reports.

Before writing code for a step, say in plain words what you will build and how it will be checked, and wait for a yes.

## Checks you can run today

```
python3 2-data/samples/verify_samples.py
```

It should end with `ALL OK`.
