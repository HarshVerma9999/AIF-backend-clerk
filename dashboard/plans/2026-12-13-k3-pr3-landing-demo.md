# K3 pull request 3: landing page, Audit sample, Learning, demo mode and Vercel

> Written 13 December 2026 from `dashboard/SPEC.md` sections 3.1, 3.5, 3.7, 6, 7 and 11. Stacked on pull request 2 (#44).

**Goal:** finish every page of the dashboard and make a static demo build that Vercel can host.

**Architecture:** two new API views (`/api/audit-sample`, `/api/learning`) that only read files and the store. A snapshot command calls every GET route of the API in-process and saves the answers in one JSON file. In demo mode the front end answers the same paths from that file, so every page works on Vercel with no back end. The landing page is a React Three Fiber port of the approved prototype.

**Tech stack:** FastAPI, SQLite, React 18, Vite, Tailwind, three 0.160 and @react-three/fiber 8 (all free).

## Global constraints

- Plain code only. No model is called anywhere.
- No hand-typed numbers. The landing counters and stack summary come from the results file, through the API or the snapshot.
- Simulated data and invented names only. The snapshot is built on a fresh scratch database, so no real clerk name gets in.
- The snapshot never holds an answer-key column (`pair_record_id`, `same_trade`, `break_field`, `harmless_diff_types`, `split`, `rounding_gap`, `layout_id`). A test checks this.
- The matcher's lane, H3's lane (`src/safety/`) and A3's lane are not touched. K3 only reads their output files.
- In demo mode nothing is written anywhere except the browser's own storage, and a banner says so.

## Task 1: Audit sample and Learning views in the API

**Files:** `src/api/main.py`, `tests/test_api.py`

- `GET /api/audit-sample`:
  - Reads H3's sample file `data/out/<run>/<profile>/audit_sample.csv` (columns `ours_id, theirs_id, score, picked_because`) and, if present, `results/safety_<profile>.json` for H3's alarm.
  - The layout is a proposal until Harsh agrees it on #18.
  - If the sample file is missing, it returns `available: false` and the command `python3 run_safety.py --run <run> --profile <profile>`.
  - It always returns the clerk's running count from `audit_checks` (random part only), the exact 95% upper bound from `src.common.stats.cp_upper`, and the stated limit from `model.json`.
  - The alarm is H3's to raise. K3 shows it and never computes it.
- `POST /api/audit-sample/check`: body `ours_id, theirs_id, result, clerk`. It returns 404 if the pair is not in the sample and 422 for a bad result or a missing name. Otherwise it saves through `store.record_audit_check` and returns the new counts and bound.
- `GET /api/learning` returns:
  - verdicts stored, split into real and `simulated`;
  - the held-for-second-person count and rows from `held_for_second_person.csv`;
  - every round from `learning_log.jsonl` (newest last);
  - `verdicts_through` from `model.json`;
  - `results/learning.json` as it is, or null;
  - the command `python3 run_learning.py --run <run> --profile <profile> --db <db>`.
- Tests: the empty audit sample names the command; a check needs a pair from the sample and a name; the bound comes from `cp_upper`; learning counts real and simulated verdicts apart and reads the last round.

## Task 2: the snapshot

**Files:** `src/api/snapshot.py` (new), `tests/test_api.py`, `dashboard/public/snapshot.json` (generated)

- `python3 -m src.api.snapshot --run trial --profile easy --cases 300 --out dashboard/public/snapshot.json`.
- It builds the app on a scratch database in a temporary folder and runs the stand-in desk once, so the approvals and the audit trail have content.
- It calls each GET route with the FastAPI `TestClient` and stores `{path: body}`. Errors are stored as `{"__error__": status, "detail": ...}`, so demo mode shows the same empty states as live mode.
- It covers health, overview, both case lists, up to N case details (lowest score first), feedback, approvals, audit trail, verify, audit sample and learning.
- Test: build a snapshot from the test fixtures and check that no key anywhere is a forbidden column. If the committed `dashboard/public/snapshot.json` exists, check it too.

## Task 3: demo mode in the front end

**Files:** `dashboard/src/lib/api.ts`, `dashboard/src/lib/demo.ts` (new), `dashboard/src/components/app-shell.tsx`, no env file

- `DEMO = import.meta.env.VITE_DATA_MODE === "demo"`. `call()` sends demo requests to `demoCall()`, which loads `/snapshot.json` once.
- GET answers from the snapshot, plus anything saved in this browser.
- POST to feedback and audit-sample checks the same rules as the API and saves to `localStorage`. POST to approvals changes nothing and answers `demo: true`.
- The app shell shows a banner in demo mode: "Demo: a snapshot of the trial run. Anything you save stays in this browser."
- A production build is demo mode unless `VITE_DATA_MODE=live` is set (no env file, which the repository ignores). `npm run dev` stays live.

## Task 4: the Audit sample and Learning pages

**Files:** `dashboard/src/pages/AuditSample.tsx`, `dashboard/src/pages/Learning.tsx` (new), `dashboard/src/App.tsx`, `dashboard/src/lib/api.ts`

- Audit sample:
  - A bound card (checked, wrong, upper bound against the limit, and the plain sentence for what it means).
  - H3's alarm banner when the file says so.
  - The sample table with Confirm or Reject per row.
  - The empty state names the command and says H3 (Harsh) produces it.
- Learning:
  - Verdict counts (real and simulated kept apart), held for a second person, and the last round (promoted or kept, and why).
  - The curve file shown as its own tables, or an empty state naming A3 Phase 5.
  - The note that retraining is a batch job a person starts.

## Task 5: the landing page

**Files:** `dashboard/src/pages/Landing.tsx`, `dashboard/src/landing/scene.ts`, `dashboard/src/landing/HeroCanvas.tsx` (new), `dashboard/src/App.tsx`, `dashboard/package.json`

- Port the prototype: the same textures, slips, stack, stamp, the not-sure pair, the pair that glides in every 3.6 s, lights, camera and pointer parallax.
- The objects are built by plain three.js functions in `scene.ts` and rendered inside an R3F `<Canvas>`, which handles `useFrame`, pointer events and `onPointerMissed`.
- Click cards as in the prototype, rendered by React. Close with ×, Esc or a click on empty space.
- The counters and stack summary come from `/api/overview`. If it is not there, they show a dash, never a typed number.
- Reduced motion: no parallax and no incoming pair.
- The canvas is lazy-loaded, so `/app` does not download three.js.
- Routes: `/` is the landing page and `/app/*` is the dashboard.

## Task 6: Vercel config, tests, build and live check

**Files:** `dashboard/vercel.json` (new), `dashboard/README.md`, `docs/explain/k3.md`

- `vercel.json`: Vite build, output `dist`, SPA rewrite to `index.html`.
- README: how to rebuild the snapshot, and how Krishna links Vercel (root directory `dashboard/`). Claude creates no account.
- Run `pytest` for the K3 tests and the full suite, `npm run build` (demo), then check every page in the browser in live mode and in a demo build.
