# K3 dashboard: design spec

Draft for Krishna's review, 12 December 2026. Task K3, issue #22. Owner: Krishna Mathur.

This page fixes what K3 builds and how, before any code. It records the choices Krishna made in the design session, and lists the few that are still open (section 12).

## 1. What K3 is

The dashboard is the main screen of the project. A clerk sees what the matcher could not decide by itself, compares the two records, gives a fixed-choice verdict and a note, and presses Enter. The verdict goes into the SQLite `feedback` table, and Atharva's learning job (A3) learns from it. The dashboard also shows the headline results, the audit sample, the actions waiting for approval, the learning rounds and the audit trail.

It is a course prototype. Every number is simulated and labelled so, and a person approves every action. Nothing leaves the laptop.

## 2. Decisions made in the design session

| Topic | Choice | Why |
|---|---|---|
| Overall approach | A believable clerk tool that looks premium. 3D only in signature moments; all review work is fast 2D | The rubric marks the research. A clerk needs speed and exact numbers, and 3D makes exact reading worse |
| Visual language | Krishna's FinCopilot design system, light theme | Krishna's own proven style; it looks professional and is already built from free parts |
| Landing page | The paper-counterfoil 3D hero, as approved, plus click-for-details | It tells the product in one picture: two halves of a trade join, or wait for a person |
| Landing prototype | `dashboard/prototype/landing-hero.html` is the approved reference. The build must look the same | Krishna rejected a scroll version with close-up camera shots, so this composition is fixed |
| Review work | Plain 2D: case list, side-by-side records, keyboard verdicts | Speed, accessibility and readable screenshots for the report |

## 3. What the user sees

### 3.1 Landing page (route `/`)

- **Layout:** the approved prototype. A FinCopilot-style top bar, then on the left the badge, headline ("Every trade matched, or honestly marked not sure."), sub line, two buttons, the trust line and three counters (439 / 27 / 0). On the right is the 3D scene.
- **3D scene:** paper slips with printed confirmation fields, a barcode and a perforated edge. Matched counterfoils sit in a neat stack with a "MATCHED" stamp. A not-sure pair hovers off to the side with a visible gap, an amber tab and the differing quantity highlighted. A new pair glides in every 3.6 seconds and joins onto the stack.
- **Clicks:**
  - The top slip of the stack opens that document's fields.
  - The side of the stack opens the matched summary.
  - The not-sure pair opens a mini case with an "Open in review queue" link.
  - The pair gliding in opens "Joining now".
  - Hover tints the object. Close the card with ×, Esc or a click on empty space.
- **Data:** the counters and the stack summary come from `results/stage3_<profile>.json` (in demo mode, from the snapshot). The slip contents are fixed sample documents labelled as samples.
- **The counter never animates upward.** It shows the real number only.

### 3.2 App shell (routes under `/app`)

FinCopilot's `AppShell`:
- A 256 px sidebar with the wordmark, the six pages and the active page as an emerald pill. A "Demo workspace: simulated data only" note sits at the bottom.
- A top bar with the run and profile chosen (for example "Trial run · default profile"), a "Simulated data" badge, the clerk's name and a theme toggle.
- The first visit asks for the clerk's name. It is stored in the browser and sent with each verdict.

### 3.3 Overview (`/app`)

- **Page header:** "Overview" with buttons for "Open review queue" and "Export".
- **Summary:** a 2D summary card with the headline sentence and a split bar of matched / not sure / not matched (439 / 27 / 4 on the trial run). There's no 3D on this page, because the 3D lives on the landing page. This is an open question; see 12.
- **Ring gauges:** matched by itself, sent to a person and not matched (FinCopilot `Gauge`).
- **Stated limit card:** the limit, whether it is certified, the clean matches needed against those found (2,995 and 416 on the trial run) and the limits that are certified.
- **Method comparison:** three methods on the same days, as FinCopilot `BarViz`-style bars.
- **"Waiting for you":** the top five cases.
- **Status row:** audit sample, approvals, learning and audit trail.
- **Data:** `results/stage3_<profile>.json` and the counts from `status.csv`. Every number has its source on hover.

### 3.4 Review queue (`/app/review`)

The main working page.

- **Tabs:** Not sure, Not matched and Done today.
- **Case list:** filter chips by reason (two possible partners, broker never seen, below threshold), sorted by score, lowest first. The 4b files carry no deadline, so the list doesn't show one. Each row shows the case id, reason, broker, score and the first differing field.
- **Case panel:**
  - Our record and the broker's record side by side.
  - Each differing field has an icon, amber text and a plain reason, such as "cut to the minute", "two digits swapped", "one tick" or "exactly 1 hour".
  - The rival partners from `candidates.csv`, with their scores.
  - Earlier notes on similar cases: the same broker and the same differing field.
- **Verdict:** six fixed choices, keys 1 to 6, matching A3's codes (section 6.2). "Real break" asks for the break type. "Partner is another record" asks the clerk to pick the partner from the rivals.
- **Note:** a text box. Enter saves the verdict and the note; Shift+Enter makes a new line. A save without a verdict, or without a needed break type or partner, is refused next to the field.
- **After saving:** a confirmation line shows the case, verdict, time and model version, and the next open case opens.
- **Keyboard:** J and K move between cases, 1 to 6 choose a verdict, Enter saves and Esc clears.

### 3.5 Audit sample (`/app/audit-sample`)

Harsh's safety net, Net 1 (H3):
- Today's random automatic matches, plus the lowest-scoring ones, for the clerk to confirm or reject.
- A running count of checks and wrong matches, and the exact upper bound against the limit. The bound is plain code: `src.common.stats.cp_upper`.
- When H3's rule raises the alarm, a banner says automatic matching is paused until a person looks.
- Until H3's file exists, the page shows an empty state that names the command to run.

### 3.6 Approvals (`/app/approvals`)

- Proposed actions wait as pending: for example, a query to a broker, or closing a case as matched.
- Each shows its draft and who proposed it, with Approve and Reject. Reject needs a reason.
- An approved action runs a stub that only writes to the audit trail, and the page says "nothing left the laptop". No action runs without a named person.

### 3.7 Learning (`/app/learning`)

- Verdicts stored, split into real clerk and `simulated`.
- Verdicts held for a second person.
- The last learning round: promoted or kept, and why (from `learning_log.jsonl`).
- The learning curve from `results/learning.json` (A3, Phase 5), with the wrong-match count per round, for the careful clerk and the clerk who is wrong 5% of the time.
- A note that retraining is a batch job a person starts (`python3 run_learning.py --run trial --db <path>`), never live.

### 3.8 Audit trail (`/app/audit-trail`)

- An append-only table of events: verdict saved, action proposed, approved, rejected or stub run, audit check confirmed or rejected.
- Each row shows the hash of the row before it.
- A "Verify chain" button calls the same check as `python3 -m src.approval verify` and shows intact, or the first changed row.
- **Stretch:** a small 3D hash chain above the table that cracks from a changed row. It is built only if time allows; the table is the required part.

## 4. Visual system

Taken from FinCopilot (`frontend/app/globals.css`, `tailwind.config.ts`, `components/ui/*`):

| Token | Light value |
|---|---|
| Background | `hsl(210 40% 98%)` |
| Text | `hsl(222 47% 11%)` |
| Muted text | `hsl(215 19% 42%)` |
| Border | `hsl(214 32% 89%)` |
| Accent (emerald) | `hsl(160 84% 36%)` |
| Positive / warning / danger | `hsl(160 84% 34%)` / `hsl(32 95% 44%)` / `hsl(0 74% 48%)` |
| Radius | `0.85rem`; cards `rounded-xl` |
| Card shadow | `0 1px 2px hsl(222 47% 30% / .06), 0 8px 24px -12px hsl(222 47% 30% / .18)` |

- **Fonts:** Inter for text and JetBrains Mono for every number, with tabular figures.
- **Components copied from FinCopilot:** `AppShell`, `PageHeader`, `EmptyState`, `Card`, `Badge` (accent, positive, warning, danger, outline), `Button` (default emerald, secondary, ghost, outline, danger), `Skeleton`, `Gauge`, the chart kit, and the `grid-bg` and `text-gradient` utilities. They copy over as-is: plain Tailwind with `class-variance-authority`, `clsx` and `tailwind-merge`.
- **Status:** colour is never the only signal. Every status has a word or an icon.
- **Motion:** Motion (`motion/react`), 180 to 260 ms, spring transitions. `prefers-reduced-motion` turns off the 3D drift and the pair loop, and shows the scene still.
- **Theme:** light by default. Dark is an open question; see 12.

### 4.1 3D rules

- **Where:** the landing page, and the stretch hash chain only.
- **Built with:** React Three Fiber and drei (the user asked for R3F), ported from the vanilla three.js prototype. The settings stay the same: ACES tone mapping, a RoomEnvironment light, soft shadows, canvas-drawn slip textures, `dpr` capped at 2.
- **Loading:** the canvas is lazy-loaded behind a still image, so the page works without WebGL.
- **Accessibility:** every clickable 3D object can also be reached from a list of buttons, for the keyboard and screen readers.

## 5. Architecture

```
results/*.json ─────────────┐
data/out/<run>/<profile>/   ├──> src/api (FastAPI, plain code) ──> dashboard (React, live mode)
  matches.csv, status.csv,  │        │
  candidates.csv, model.json│        └──> src/approval/store.py (SQLite) <── run_learning.py (A3, read only)
data/notegen/<run>/ (records via src.ingest.readers.read_stage3)
                                       python3 -m src.api.snapshot ──> dashboard/public/snapshot.json (demo mode, Vercel)
```

- **The dashboard never imports the matcher.** It reads the files the matcher wrote (MASTER_INSTRUCTIONS 4b). Records are read only through Yash's `read_stage3`, which never opens `key/`. The API never reads the answer key, the hold-outs or the test split.
- **The field comparison in the API is our own plain code.** It compares the shared record fields; it does not reuse `src/matcher/compare.py`.

### 5.1 Files

| Path | What |
|---|---|
| `src/approval/store.py` | The `feedback` table and audit-sample checks as plain functions: `connect`, `save_feedback`, `list_feedback`, `append_event`, `list_events`, `verify_chain`, `record_audit_check`. The audit trail itself is `src/audit/log.py` (#14), in the same SQLite file |
| `src/approval/__main__.py` | `python3 -m src.approval verify` |
| `src/api/main.py` | FastAPI app and endpoints (6.4) |
| `src/api/cases.py` | Builds cases from the 4b files and the records, plus the plain field comparison |
| `src/api/snapshot.py` | `python3 -m src.api.snapshot` writes the demo snapshot |
| `dashboard/` | Vite + React + TypeScript + Tailwind app (`src/pages/*`, `src/components/ui/*`, `src/three/*`) |
| `dashboard/prototype/landing-hero.html` | The approved hero, kept as the visual reference |
| `tests/test_dashboard_store.py`, `tests/test_api.py` | Python tests (8) |

The database file defaults to `data/out/approval/clerk.sqlite`, which is already git-ignored under `data/out/`.

## 6. Data contract

### 6.1 Inputs

| Source | Used for |
|---|---|
| `results/stage3_<profile>.json` | Overview numbers, the stated limit, method comparison, model version |
| `data/out/<run>/<profile>/status.csv` | The not-sure and unpaired cases, and their reasons |
| `data/out/<run>/<profile>/candidates.csv` | The rival partners and scores for a case |
| `data/out/<run>/<profile>/matches.csv` | The matched pairs and their differences |
| `data/out/<run>/<profile>/model.json` | `model_version` written with each verdict |
| `data/out/<run>/<profile>/learning_log.jsonl`, `held_for_second_person.csv` | Learning page |
| `results/learning.json` (A3, Phase 5) | Learning curve |
| H3 output (`results/safety_<profile>.json` plus a per-match sample file) | Audit sample page. The file layout is to be agreed with Harsh on #18 |

The 4b files cover the validation part of the calibration days only, so nothing from the test split reaches the dashboard.

### 6.2 The `feedback` table

These columns are exactly as MASTER_INSTRUCTIONS 4b says, because A3 reads them with `SELECT *`:

| Column | Value |
|---|---|
| `case_id` | `<run>/<profile>/<source>/<record_id>`, such as `trial/default/theirs/C-20418` |
| `ours_id`, `theirs_id` | The pair the verdict is about. For "partner is another record", the pair the clerk chose. Empty when an unpaired record has no partner |
| `verdict` | One of A3's codes in `src/matcher/learn.py`: `same_trade`, `not_same_trade`, `partner_is_other_record`, `real_break`, `false_alarm`, `system_wrong`. The API refuses anything else |
| `break_type` | Only with `real_break`. One of the simulator's types: `Price`, `Quantity`, `Fee`, `Date`, `Account`, `Missing`, `Duplicate` |
| `note` | Free text, shown to the next clerk. A3 never feeds it to the model |
| `clerk` | The clerk's name. Y2's simulated clerk writes `simulated`, so real and simulated verdicts are always told apart |
| `time` | ISO 8601 UTC to the second (`2026-12-12T14:02:11`). The server sets it |
| `model_version` | From `model.json` at save time |

There is no extra id column; SQLite's own row id is enough. Changing a column needs agreement on the issue first, because three tasks read this table.

### 6.3 Other tables (K3 only)

- Approvals are not a table of ours: they are the orchestrator's approval gate (`src/agents/orchestrator.py`, #14), with its stand-in agents labelled "rule-based stand-in, no model". Team decision, 12 December.
- `audit_checks`: match pair, picked_because (random / lowest score), result (confirmed / rejected), clerk, time.
- `events`: written by `src/audit/log.py` (#14), not by K3 code. Triggers refuse UPDATE and DELETE, and each row's SHA-256 covers the previous row's hash.

### 6.4 API (FastAPI, `python3 -m uvicorn src.api.main:app`)

| Method and path | Does |
|---|---|
| `GET /api/health` | Mode, run, profile, model version |
| `GET /api/overview` | Overview numbers from the results file and `status.csv` |
| `GET /api/cases?status=not_sure\|unpaired` | Case list |
| `GET /api/cases/{case_id}` | Both records, differing fields, rivals, earlier notes |
| `POST /api/feedback` | Checks the verdict and break type, saves the row, appends an event |
| `GET /api/audit-sample`, `POST /api/audit-sample/{id}` | Sample and confirm or reject; returns the running bound |
| `GET /api/approvals`, `POST /api/approvals`, `POST /api/approvals/{id}/approve`, `POST /api/approvals/{id}/reject` | Approval gate; reject needs a reason, approve needs a clerk name |
| `GET /api/learning` | Counts and the last round |
| `GET /api/audit-trail`, `GET /api/audit-trail/verify` | Events and the chain check |

## 7. Two modes

- **Live mode:** `VITE_DATA_MODE=live`. The app calls the API at `VITE_API_URL`, and verdicts and notes go to SQLite. Two commands go in `dashboard/README.md`: start the API, start the app.
- **Demo mode:** `VITE_DATA_MODE=demo`, used on Vercel. A static build reads `dashboard/public/snapshot.json`. Notes are kept in the browser only, and a banner says so. Approve and save show what would happen and write nothing.
- **The snapshot:** simulated data and invented names only: a few hundred cases from the trial run plus the results numbers. No hold-out, no test label, no answer-key field. A test checks its columns.
- **Vercel:** free Hobby plan, root directory `dashboard/`. Krishna links the repo once in the browser. Claude does not create accounts or enter passwords.

## 8. Rules this must keep

- Free tools only: React, Vite, Tailwind, Recharts, three, R3F, drei, Motion, lucide-react, FastAPI, uvicorn and SQLite are all free.
- Plain code decides. No language model in the dashboard or the API.
- A person approves every action that leaves the system. Stub actions only write to the log.
- Three answers: Matched, Not matched, Not sure. The words in the interface are break, case, not sure and approval gate.
- No hand-typed numbers. Every number comes from a results or output file, and samples are labelled as samples.
- A "Simulated data" badge is on every page. No real firm names, account numbers or personal data.
- Real and simulated clerk verdicts are kept apart.
- The matcher's lane is not touched. The answer key, hold-outs and test split are never read.

## 9. Errors and empty states

| Situation | What the clerk sees |
|---|---|
| A 4b file is missing | An empty state naming the command: `python3 run_stage3.py --run trial` |
| The API is down in live mode | A banner with Retry. Nothing is lost, because the note stays in the box |
| A verdict is refused | The API's reason shown next to the field |
| A save fails | The note stays, with "Couldn't save. Try again." |
| Demo mode | Every save says it stayed in this browser |
| H3 or A3 output not there yet | An empty state that says which task produces it |

## 10. Testing and done-when

These come from the K3 card:

- `python3 -m pytest -q tests/test_dashboard_store.py`: a verdict and note are saved; no action runs without approval; a changed row breaks the chain; a wrong verdict code is refused.
- `python3 -m pytest -q tests/test_api.py` (FastAPI `TestClient`): the API saves a verdict and note; it refuses a verdict outside the six codes; it refuses `real_break` without a break type; it refuses approval without a clerk; the snapshot has no forbidden columns.
- A3's `read_feedback` reads a database written by `save_feedback`. This is a cross-task test, so the two pieces fit.
- Live mode starts on trial data with the two commands, and every page loads.
- `npm run build` succeeds in demo mode, and the Vercel link is posted on #22.
- Screenshots of the landing page and the six pages go in `final-submission/figures/`.
- `docs/explain/k3.md` holds the one-page explainer with five exam questions.

## 11. Pull requests, in order

1. **Store, API (feedback and cases) and the Review queue page in live mode on trial data, with tests.** This unblocks A3, so it goes first.
2. Overview, Approvals and Audit trail pages.
3. Landing page (R3F port of the prototype), the Audit sample and Learning pages with empty states, demo mode, the snapshot and the Vercel config.
4. Screenshots, `docs/explain/k3.md`, and the Vercel link on the issue.

Each pull request leaves `main` with a dashboard that starts.

**Ask Harsh to add to `requirements.txt`:** `fastapi`, `uvicorn` and `httpx` (`httpx` is needed by FastAPI's test client). The front-end packages live in `dashboard/package.json`.

## 12. Open questions for Krishna

1. **Overview:** a 2D summary only (the default here), or also a small 3D scene?
2. **Dark theme:** keep FinCopilot's theme toggle with its dark colours, or light only? Light only is less work.
3. **Audit sample file layout:** to agree with Harsh on #18 before PR 3.
4. **Routes:** the landing page at `/` and the dashboard at `/app` on Vercel, as written here?
