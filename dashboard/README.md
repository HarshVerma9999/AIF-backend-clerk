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
