# Counterfoil dashboard (K3)

The clerk's review screen. Simulated data only. Design and plan: `SPEC.md`, `plans/`.

## Live mode on trial data: two commands

First build the trial data and the matcher's output once:

```bash
python3 -m src.notegen --run trial && python3 run_stage3.py --run trial --profile easy
```

Then, in two terminals from the repository root:

```bash
python3 -m uvicorn src.api.main:app --reload
```

```bash
cd dashboard && npm install && npm run dev
```

Open http://localhost:5173. Verdicts and notes go to `data/out/approval/clerk.sqlite` (git-ignored).
Check the audit trail with `python3 -m src.approval verify`. The learning job reads the same file:
`python3 run_learning.py --run trial --db data/out/approval/clerk.sqlite`.

Settings: `CLERK_RUN` (default `trial`), `CLERK_PROFILE` (`easy`, `medium` or `hard`; default `easy`), `CLERK_DB`.

## Keyboard

J and K move between cases, 1 to 6 pick a verdict, Enter in the note saves, Esc clears.

## Pages that work in live mode

Overview, Review queue, Approvals and Audit trail.

- **Approvals** is the approval gate from pull request #14. The orchestrator runs today's cases through the agent
  pipeline (rule-based stand-ins, no model) and is the only part that can send, and only after a named person
  approves the exact draft. Sending is #14's stub: an in-memory outbox and the audit trail. It needs #14's simulated
  trade data and case book, built once with:

  ```bash
  python3 -c "from src.simulator.splits import generate; generate(); from src.agents.casebook import CaseBook; CaseBook.load_or_build('trades', 'valid')"
  ```

  On this Mac the generator did not reproduce the committed files: it rewrote `data/reference/*.csv` and
  `data/locked_test_lock.json`, and `tests/test_core.py::test_locked_test_set_unchanged` then failed. Restore them
  with `git checkout data/reference data/locked_test_lock.json`, and move `data/sim/` out of the repository once the
  case book is cached in `data/agents/` (the dashboard needs only the cached book).
- **Audit trail** is `src/audit/log.py` (#14): clerk verdicts and agent steps in one chain, checked by "Verify chain".
