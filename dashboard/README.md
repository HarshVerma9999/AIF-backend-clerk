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

## Pages

The landing page (`/`) and six pages under `/app`: Overview, Review queue, Audit sample, Approvals, Learning and
Audit trail.

- **Landing page** is the React Three Fiber port of `prototype/landing-hero.html`. Click a slip, the stack, the
  not-sure pair or the pair gliding in. Its counters and stack card come from the results file; the slips are samples.
- **Audit sample** shows H3's Net 1. It reads `data/out/<run>/<profile>/audit_sample.csv` (columns `ours_id,
  theirs_id, score, picked_because`) and the alarm from `results/safety_<profile>.json` (key `alarm`). This layout is
  K3's proposal until Harsh agrees it on #18. Until H3's file exists the page names the command
  `python3 run_safety.py --run trial --profile easy`. The running bound is `src.common.stats.cp_upper`.
- **Learning** reads A3's `learning_log.jsonl`, `held_for_second_person.csv` and `results/learning.json`, and shows an
  empty state for each file that is not there yet.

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

## Demo mode and Vercel

**Live demo:** https://counterfoil-dashboard-three.vercel.app (simulated data; anything you save stays in your browser).


Demo mode is a static build that reads `public/snapshot.json`. No back end, and anything the clerk saves stays in the
browser (a banner says so). `npm run build` builds demo mode unless `VITE_DATA_MODE=live` is set; `npm run dev` stays live.

Rebuild the snapshot after a new matcher run (from the repository root):

```bash
python3 -m src.api.snapshot --run trial --profile easy
```

It uses a scratch database, so no real name or note gets in, and `tests/test_api.py` checks that no answer-key column
is in it.

The demo is deployed from Krishna's Vercel account (free Hobby plan, project `counterfoil-dashboard`). To redeploy after a change, run `vercel deploy --prod` in `dashboard/`. To connect it to GitHub instead, do this once in the browser:

1. Sign in at vercel.com with GitHub.
2. Choose "Add New Project" and import the repository.
3. Set the root directory to `dashboard/`. The framework is Vite, and `vercel.json` already sets the build and the
   page routes.
4. Deploy, then post the link on issue #22.
