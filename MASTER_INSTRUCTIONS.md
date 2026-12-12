# Master instructions: the last two days

Written 12 December 2026. This file is for the four team members **and for each member's Claude**. If you are Claude, read all of it before you do anything, then follow Section 1.

The goal: finish the whole project in two days. That means a harder data set, a safety net for wrong matches, a dashboard where the clerk reviews cases and the system learns from the verdicts, final results, the final report and the presentation. Every task below is also a GitHub issue with the same code in its title, such as `[A2]`.

## 1. Claude: how to start every session

1. Ask the person which team member they are (Harsh, Krishna, Atharva or Yash), unless they have told you. Work only on that member's tasks.
2. Run `git checkout main && git pull`.
3. Read this file and `CLAUDE.md`. If the member is Harsh, also read all of `docs/handoff/PLANNING_THREAD_CONTEXT.md`: the planning was done in a chat, and you start without it. In Section 7 read only your member's task cards. Read other files only when your task card names them. Do not read `vault/`, `planning/`, `decks/` or `design/`.
4. Pick that member's first task that is still open and whose "Needs first" line is satisfied. Check with `gh issue list --search "[A2] in:title"` (use the member's code).
5. Say in plain words what you will build and how it will be checked, and wait for a yes. `CLAUDE.md` asks for this and it still holds.
6. Do one task, open one pull request (Section 5), comment on the issue, and stop. Start the next task in a fresh session.

If a task card and the code disagree, or a "Needs first" item is missing, stop and tell the person. Do not guess, and do not do another member's task to unblock yourself.

## 2. What we will finish, and what we cut

The course marks a research report and a presentation. It gives no marks for a product. So effort goes to the primary question first.

| Research question | In these two days |
|---|---|
| RQ2, matching with a stated limit (primary) | Full: hard data, three methods, the limit, the locked test once |
| RQ3, triage | Full on Stage 3 data |
| RQ4, investigation | Built: the agent pipeline from pull request #14 (`src/agents/`), so far run with rule-based stand-ins only. Task Y5 runs the same agent bench with a local model through Ollama. Results from stand-ins are always labelled "rule-based stand-in, no model" |
| RQ5, the whole system | Reduced: six stress scenarios, not twelve. No real platform files unless one arrives |
| RQ1, reading documents | Cut to a note: the fixed-template reader's round-trip check only. No document model |
| New: catching wrong automatic matches | Full: three safety nets and an experiment (Section 2b, task H3) |
| New: learning from the clerk | Full: verdicts and notes stored, a guarded retraining job, a learning curve (Section 2c, tasks K3 and A3) |
| New: the dashboard | Full: the main screen of the project, as a web app with a public demo on Vercel (task K3) |

The report says each of these cuts openly. The interim submission in `interim-submission/` is frozen; nobody edits it.

Why harder data: on today's data, plain rules pair 97.6% and our matcher 98.7%, with no wrong match either way. The threshold sits at the bottom of its grid, so the stated limit was never tested. Both sides carry the same order reference and execution time, and the record ids line up.

## 2b. How we catch a wrong automatic match

This is the question we were asked in class and could not answer. Every member must be able to explain it.

First, the words. A **wrong automatic match** (a false positive) is when the system says Matched but the two records are not the same trade. It is the worst error: it hides a real break, and no clerk looks at it, because the clerk only sees Not sure and Not matched. A **missed break** is different: the right two records are paired, but a difference between them is not flagged.

We do not rely on one defence. There are two that prevent and three that detect.

| | Defence | What it does | Task |
|---|---|---|---|
| Prevent | The stated limit | The system matches by itself only above a threshold tested on days it has never seen: at most 1 in 1,000 wrong, with 95% confidence | A1, A2 |
| Prevent | The doubt rule and new-broker rule | Two possible partners, or a broker never seen: no automatic match, a person looks | A2 |
| Detect | Audit sample | A person checks a random sample of automatic matches every day. That gives a live measured error rate with a bound. Over the limit: automatic matching stops | H3, K3 |
| Detect | Displaced-partner check | A wrong match steals a record from another trade, so that trade's real partner is left over. Each leftover record is compared with records already matched; a better fit reopens the match | H3 |
| Detect | Second opinion | An independent simple checker; where it disagrees with a match, a person looks | H3 |

Also: the field comparison after pairing flags any matched pair whose details differ, and a wrong pair usually differs somewhere.

What this cannot do: prove there is never a wrong match. It can state a limit, measure against it every day, and stop when the measurement goes over. The report gives the numbers: how many wrong matches each net caught on hard data, and how many it missed. In real use, later events (a settlement that fails, a cash statement that does not add up) are a fourth net; we name it but do not build it.

## 2c. How the system learns from the clerk

Agreed by the team and approved by Dr. Guha. The clerk reviews every Not sure and Not matched case on the dashboard. Under the tables the clerk picks a verdict and types a note, and pressing Enter saves both to the database.

- **The verdict** is a fixed choice (same trade; not the same trade; the partner is this other record; real break of this type; false alarm; the system was wrong). This is what the model learns from, because a model needs a label, not a sentence.
- **The note** is free text. It is stored with the verdict, shown to the next clerk who opens a similar case, and kept in the audit trail. It is not fed to the model as it is.
- **Retraining** is a batch job a person starts. The new model replaces the old one only if it still passes the stated limit on the calibration days. If it fails, the old model stays. So one careless verdict cannot make the system worse.
- **Proof that it learns**: treat one broker as new, feed the clerk's verdicts in rounds, and plot how much more the system pairs by itself for that broker after each round, with the wrong-match count beside it.

Say "learns from the clerk's verdicts in guarded rounds". Do not say it trains itself live, because it does not.

## 3. The layers

Work moves in layers. A layer is done when its gate is true. Do not start a task whose layer needs a gate that is not yet true.

| Layer | Name | Gate | Target (Dubai time) |
|---|---|---|---|
| L0 | Set up | This plan is on `main`. Everyone has pulled. | Sat 12 Dec, morning |
| L1 | Foundations | Work that needs nothing from anyone else. All L1 pull requests merged. | Sat 12 Dec, 16:00 |
| L2 | Hard data ready | Yash has built the full hard data set and shared the matcher pack. | Sat 12 Dec, 22:00 |
| L3 | Results on training and calibration days | Stage 3 results are merged. The matcher is frozen with the tag `matcher-frozen`. | Sun 13 Dec, 13:00 |
| L4 | The locked test, once | Yash has scored the frozen matcher on the locked test split one time and merged the result. | Sun 13 Dec, 17:00 |
| L5 | Report, deck, hand-in | The final report and the deck are built from the results files and checked against the rubric. | Sun 13 Dec, 23:59 (the deadline) |

The targets are a guide. The gates are the rule.

## 4. Who does what

Each member has four tasks (Yash five, with the small task Y5). Yash has a Claude Pro plan and the other three have Max, so Yash's tasks are small for Claude and heavy on his own laptop (long runs in his terminal). The large code tasks sit with the Max plans. Harsh has the tasks that lean most on the planning thread: the hard-data design, the safety net for wrong matches, and holding `main` together. That thread was a chat, and every Claude Code session starts fresh, so its context is written down in `docs/handoff/PLANNING_THREAD_CONTEXT.md`.

| Member | Plan | Report section | Tasks |
|---|---|---|---|
| Harsh Verma | Max | Introduction, Conclusions | H1, H2, H3, H4 |
| Krishna Mathur | Max | Literature survey, References | K1, K2, K3, K4 |
| Atharva Soundankar | Max | Formulation, Results | A1, A2, A3, A4 |
| Yash Petkar | Pro | Data and evaluation design | Y1, Y2, Y3, Y4, Y5 |

### Lanes: the files each member may change

Stay in your lane and pull requests will not clash.

| Member | Lane |
|---|---|
| Harsh | `MASTER_INSTRUCTIONS.md`, `CLAUDE.md`, `README.md`, `DECISIONS.md`, `requirements.txt`, `docs/handoff/`, `src/safety/`, `run_safety.py`, his two section files, `final-submission/deck/`. For H2 only: `src/notegen/` and `config/notegen.yaml` |
| Krishna | `1-literature-survey/`, `final-submission/` (builder, references, his section, all built files), `dashboard/`, `src/api/`, `src/approval/` |
| Atharva | `src/matcher/`, `src/domains/stage3.py`, `run_stage3.py`, `run_learning.py`, `run_m2.py`, `3-model-and-methodology/`, his two section files, `results/stage3_*` |
| Yash | `src/notegen/` (owner after H2), `src/payoutsim/`, `src/ingest/`, `src/scorecard/`, `src/simulator/`, `src/agents/`, `src/evals/`, `src/guardrails/`, `src/audit/`, `src/domains/payouts.py`, `config/`, `2-data/`, `run_final_test.py`, his section file, `results/final_test.json`, `results/stress_*` |

Shared files with one owner: `requirements.txt`, `README.md` and `DECISIONS.md` belong to Harsh; ask in a pull request comment. `src/common/` changes need a yes from both Atharva and Yash. Tests go in a new file per task, so nobody edits the same test file.

Nobody changes `planning/`, `proposal/`, `decks/`, `design/`, `vault/` or `interim-submission/`.

### 4b. The files the parts pass to each other

The dashboard, the safety net and the learning job never import the matcher. They read what it wrote. Atharva's `run_stage3.py` writes these for every run, into `data/out/<run>/<profile>/` (git-ignored):

| File | Columns |
|---|---|
| `matches.csv` | `ours_id`, `theirs_id`, `stage` (exact or model), `score`, `differences` (empty when clean) |
| `status.csv` | `record_id`, `source` (ours or theirs), `status` (matched, not_sure, unpaired), `reason` |
| `candidates.csv` | `ours_id`, `theirs_id`, `score` for every scored pair, so a case can show its rivals |
| `model.json` | model version, threshold, date trained, number of clerk verdicts used |

The clerk's verdicts live in the SQLite table `feedback` (Krishna, `src/approval/store.py`): `case_id`, `ours_id`, `theirs_id`, `verdict`, `break_type`, `note`, `clerk`, `time`, `model_version`. Change a column only by agreeing in the issue first, because three tasks read these.

## 5. Branches and pull requests

1. Never push to `main`. Never force-push a branch someone else uses.
2. One task, one branch, one pull request. Branch name: `<name>/<task>-<short-words>`, for example `atharva/a2-stage3-pipeline`. Always branch from a fresh `main`.
3. Keep a pull request small. If a task is large, open it in layers: a first pull request that adds the new files with tests, then follow-ups. Each one must leave `main` working.
4. Before you open it: `git fetch origin && git rebase origin/main`, then run `python3 -m pytest -q` and the check commands on your task card. Paste what they printed into the pull request.
5. Title: `[A2] Stage 3 matcher pipeline`. First line of the description: `Closes #<issue number>` (or `Part of #<number>` for a layer that does not finish the task).
6. Change only files in your lane. If you must touch another lane, say why in the description and ask that member to review.
7. Harsh reviews and squash-merges. If Harsh wrote it, the lane's owner reviews (Yash for H2) and Harsh merges after the yes.
8. After a merge, everyone runs `git checkout main && git pull` before the next task.
9. A clash on rebase: keep `main`'s version of files outside your lane, and re-apply only your own change. If you cannot tell, stop and ask.

### Things that never go into Git

- Data: `data/notegen/`, `data/sim/`, `data/payoutsim/`, the matcher pack. They are built locally or shared by link.
- `config/*.local.yaml` (the hold-outs).
- Real broker files, names, account numbers, client or student IDs.
- Built reports and decks, except by Krishna (K4) and Harsh (the deck).
- `node_modules/` and the dashboard's build output. The Vercel snapshot holds simulated sample cases only.

### Understand what you ship

Each member presents and answers questions on their own part, so each member must understand it fully. For every task:

1. Claude writes `docs/explain/<task>.md`, one page in plain English: what it does, why it is needed, how it was checked, what it cannot do, and five questions an examiner might ask, with answers.
2. Before the pull request, Claude asks the member three questions about the work and corrects any wrong answer. No pull request until the member can answer.
3. The member writes two sentences in their own words under "In my words" in the pull request description. Claude does not write these.

## 6. Rules that still hold

From `CLAUDE.md`. They are not relaxed because time is short.

- Free tools only. Local models through Ollama.
- Plain code decides: matching, arithmetic, thresholds, the limit, sending, booking, closing, the audit trail.
- A person approves every action that leaves the system.
- Three answers: Matched, Not matched, Not sure. When in doubt, Not sure.
- No invented results. Every number in the report comes from a file in `results/` written by a run script.
- Results on simulated data and on real files are reported apart.
- The matcher never reads the answer key, the generator or the hold-outs. The test split is scored once, by Yash, after the freeze.
- The person who plants the breaks is not the person who writes the matcher. H2 is written with Harsh's tool for Yash's lane; Atharva and his Claude do not read `src/notegen/breaks.py` or the difficulty code.
- A real clerk's verdict and a simulated clerk's verdict are always told apart, in the database and in the report.
- Use the project's words: break, case, not sure, approval gate. Simple English.

### For Yash's Claude: keep usage small

- One task per session. Read only the files on the task card.
- Do not run long jobs through Claude. Give Yash the command to run in his own terminal and wait for him to paste the last lines.
- Edit existing text; do not rewrite documents. Do not review a pull request by reading every line: run its checks.

## 7. The task cards

## Harsh Verma (Max)

### H1 · Integrator: merge the plan and PR #14, keep main healthy

- **Layer:** L0
- **Needs first:** nothing
- **Claude usage:** small
- **Files you may change:** `MASTER_INSTRUCTIONS.md`, `CLAUDE.md`, `README.md`, `DECISIONS.md`, `requirements.txt`

**Steps**

1. Merge the pull request that adds this file.
2. Pull request #14 (branch `yash/payout-sim`: the UAE payouts second domain and Yash's M2 to M5 work) was merged whole on 12 December, as the new base, after Atharva's review. Record this in `DECISIONS.md`.
3. Review and squash-merge teammates' pull requests within the hour when the checks in Section 5 pass. You are the only person who merges into `main`.
4. At each gate (L2, L3, L4) update the status line in `README.md` and the milestones table. Remove the old dates.
5. Add a library to `requirements.txt` when a teammate asks for it in a pull request comment.

**Done when**

- `main` passes `python3 -m pytest -q` after every merge.
- `DECISIONS.md` records the PR #14 decision, the two-day scope in Section 2 and the deadline (13 December 2026, 23:59 Dubai time).

### H2 · Hard-data switches in the Stage 3 generator (written for Yash's lane)

- **Layer:** L1
- **Needs first:** nothing
- **Claude usage:** large
- **Files you may change:** `src/notegen/`, `config/notegen.yaml`, `tests/test_notegen.py`, `2-data/README.md` (section 3.7 only)

**Steps**

1. Read `docs/handoff/PLANNING_THREAD_CONTEXT.md`, Section 3: it lists exactly what makes today's data easy. You write this because Yash's Claude plan is small. Yash reviews it, owns it afterwards and chooses the hold-outs. Do not read or change `src/matcher/`.
2. Add a `difficulty` block to `config/notegen.yaml` with three named profiles: `easy` (today's behaviour, unchanged output), `medium`, `hard`. Add `--profile` to `python -m src.notegen`.
3. Switches, each with a rate per profile: (a) record ids are random on both sides and no longer line up; (b) the shared venue trade id is blank on a share of broker records; (c) the order reference is missing or mistyped on a share of broker records; (d) the broker's execution time differs by seconds to minutes, is cut to the minute in some layouts, or is in another time zone; (e) some orders are filled in equal-size pieces at the same price; (f) the same share, side, quantity and account trade again on the same day; (g) price breaks go down to one tick and quantity breaks include swapped digits.
4. Stretch switch, off unless time allows: (h) one broker line confirms several of our fills at an average price. Mark it `stretch` in the config.
5. Every switch writes what it did to the answer key, so the checks can prove each clean pair differs only by its listed harmless differences.
6. Add `python -m src.notegen.pack --run <run>`: it writes `data/notegen/<run>_matcher_pack.zip` with `internal/`, `counterparty/`, `manifest.json` and the answer key rows for the train and cal splits only. No test labels and no `holdouts.csv`.
7. Extend `src/notegen/checks.py` and the tests. The same seed must rebuild the same bytes.

**Done when**

- `python3 -m src.notegen --run trial --profile hard` passes every check.
- `--profile easy` gives the same file checksums as `main` does today.
- `python3 -m pytest -q tests/test_notegen.py` passes.
- The pack holds no test labels (a test proves it).

### H3 · Safety net: catch wrong automatic matches after they are made

- **Layer:** L1 on trial data; L3 for the numbers
- **Needs first:** nothing to start; A2's output files for the numbers
- **Claude usage:** medium
- **Files you may change:** `src/safety/` (new), `tests/test_safety.py` (new), `run_safety.py` (new), `results/safety_<profile>.json`

**Steps**

1. Read Section 2b here and Section 4 of `docs/handoff/PLANNING_THREAD_CONTEXT.md` first. A wrong automatic match is the one error no clerk sees, because the system said Matched. This task builds the three nets that find them. Plain code only. Do not change `src/matcher/`; read its output files (Section 4b).
2. Net 1, the audit sample: every day pick a random share of automatic matches for a person to check, plus the lowest-scoring ones. From the random part keep a running count and an exact upper bound on the share of wrong matches. If the bound goes over the limit, raise an alarm that stops automatic matching until a person looks.
3. Net 2, the displaced-partner check: a wrong match uses up a record that belongs to another trade, so that trade's real partner is left over. For every leftover record, look for an already-matched record that fits it as well as or better than its current partner. Reopen both and send them to a person.
4. Net 3, the second opinion: an independent simple checker (rules that do not use the model's score). Where it disagrees with an automatic match, send the pair to a person.
5. Experiment on each difficulty profile, train and cal splits only: of the wrong automatic matches the matcher made, how many did each net catch, how many right matches did it send to a person for nothing, and how many checks a day does the audit sample cost. Use the simulated clerk from Y2 as the person.
6. Say what the nets cannot catch: a wrong match where both real partners are missing and the sample did not pick it.

**Done when**

- `python3 run_safety.py --run trial --profile hard` writes the results file.
- `python3 -m pytest -q tests/test_safety.py` passes, including a test where a planted wrong match is caught by Net 2.
- The result reports caught, missed and false alarms per net, not one blended number.

### H4 · Introduction, conclusions and the final deck

- **Layer:** L1 for the text; L5 for the deck
- **Needs first:** K2 for the build; L4 for the final numbers
- **Claude usage:** medium
- **Files you may change:** `final-submission/sections/1-introduction.md`, `final-submission/sections/6-conclusions.md`, `final-submission/deck/` (new)

**Steps**

1. Introduction: the problem, why now (T+1 on 11 October 2027), who it is for, the five research questions with RQ2 first, the scope and what was cut (Section 2). Start from the interim report's introduction.
2. Add the comparison with outsourcing firms and software vendors, written as context, not as a sales pitch. The rubric gives no marks for a product.
3. Conclusions: answer each research question from the results files only. Say what is simulated, what was cut, and what the limit of 1 in 1,000 still needs (a practitioner's view).
4. Deck: at most 10 slides, one presenter per section, notes for each slide. Every number comes from `results/`. Each member presents their own section (participation is 20 of 100 marks).
5. Conclusions must answer the question we were asked in class: how do we catch a wrong automatic match? Use Section 2b and the numbers in `results/safety_*.json`.

**Done when**

- Both section files build into the report with no hand-typed result.
- The deck opens, has notes on every slide, and names a presenter per slide.

## Krishna Mathur (Max)

### K1 · Literature survey and references, final

- **Layer:** L1
- **Needs first:** nothing
- **Claude usage:** medium
- **Files you may change:** `1-literature-survey/`, `final-submission/sections/2-literature.md`, `final-submission/references.md`

**Steps**

1. Start from `1-literature-survey/literature-review.md`. Apply its own list of fixes for the report. Keep the eight strands and the one-sentence contribution.
2. Write the section so each strand ends with what the project takes from it and what it leaves open.
3. `references.md` is the one reference list for the whole report, in APA. Every in-text citation in every section must appear in it, and nothing else.
4. Fix the three open items: do not call Jin et al. an "OCBC paper"; check or remove the DocILE document count; mark anything not verified as not verified.

**Done when**

- A script check (add it to K2's builder) finds no citation without a reference and no reference without a citation.
- No source is described more strongly than it was verified.

### K2 · Final report builder

- **Layer:** L1
- **Needs first:** nothing
- **Claude usage:** medium
- **Files you may change:** `final-submission/build_final_report.py` (new), `final-submission/README.md`, `final-submission/sections/` (the folder and empty section files)

**Steps**

1. One command, `python3 final-submission/build_final_report.py`, builds the Word report from the section files and the results files. Start from `interim-submission/build_report.py`; do not edit that folder.
2. Order and headings exactly as the rubric: Title, Abstract, Introduction, Literature survey, Data, Formulation, Results, Conclusions, References.
3. Sections are Markdown files, one per owner: `1-introduction.md` (Harsh), `2-literature.md` (Krishna), `3-data.md` (Yash), `4-formulation.md` (Atharva), `5-results.md` (Atharva), `6-conclusions.md` (Harsh). Create them empty with a one-line heading so nobody's pull request clashes.
4. Numbers enter the text only through placeholders such as `{{stage3.valid.share_auto}}` that the builder fills from `results/*.json`. A missing number prints as `PENDING` and the build lists every one.
5. The header carries the title, the four names, the course, the faculty and the date. No student IDs.

**Done when**

- The command runs on a clean clone and writes the `.docx` with every heading present.
- The build prints the list of `PENDING` numbers and unmatched citations.

### K3 · Dashboard: the main screen of the project, with the clerk's review queue and notes

- **Layer:** L1 on trial data; L3 with real output
- **Needs first:** nothing to start; A2's output files to show real cases
- **Claude usage:** large
- **Files you may change:** `dashboard/` (new: the web front end), `src/api/` (new), `src/approval/` (new), `tests/test_dashboard_store.py` and `tests/test_api.py` (new), `final-submission/figures/`

**Steps**

1. Reuse what pull request #14 already built: the audit trail in `src/audit/log.py` and the approval logic in `src/agents/orchestrator.py`. Build only the web dashboard and the `feedback` table on top. The Streamlit screen in `app/` is not used.
2. Three parts, all free. Front end: React with Vite and Tailwind in `dashboard/`, with Recharts for charts. Back end: FastAPI in `src/api/`, started with `python3 -m uvicorn src.api.main:app`. Database: SQLite, through `src/approval/store.py`. Ask Harsh to add `fastapi` and `uvicorn` to `requirements.txt`.
3. Two modes, chosen by one setting. Live mode runs on the laptop: the front end talks to the FastAPI back end, verdicts and notes are saved to SQLite, and the learning job reads them. Demo mode is what goes on Vercel: a static build that reads a bundled snapshot (`dashboard/public/snapshot.json`, written by `python3 -m src.api.snapshot` from the results and a few hundred sample cases). In demo mode a note is kept in the browser only, and a banner says so.
4. Vercel: free Hobby plan, root directory `dashboard/`. A person links the repo to Vercel once in the browser; Claude does not create accounts or enter passwords. Only simulated data and invented names go in the snapshot. No real broker record, no hold-out and no test label may be in it; a test checks the snapshot's columns.
5. First pull request: the store, the API and the Review queue page working in live mode on trial data. The other pages follow in later pull requests, so `main` always has a dashboard that starts.
6. Page 1, Overview: the headline numbers and charts, read from `results/*.json`. No number typed by hand. A banner says the data is simulated.
7. Page 2, Review queue: one table of Not sure cases and one of Not matched cases, read from the output files in Section 4b. Opening a case shows the two records side by side with the differing fields marked.
8. Under the tables, the clerk's verdict and a Notes box. The verdict is a fixed choice: same trade; not the same trade; the partner is this other record; real break of this type; false alarm; the system was wrong. Pressing Enter in Notes saves the verdict and the note to the `feedback` table with the case id, the clerk's name, the time and the model version. This table is what A3 learns from.
9. Page 3, Audit sample: the automatic matches picked by H3's Net 1, for the clerk to confirm or reject. The page shows the running share of wrong matches and its bound against the limit.
10. Page 4, Approvals: proposed actions wait as pending and run only after a person approves. The actions are stubs that write to the log; nothing leaves the laptop.
11. Page 5, Learning: how many verdicts are stored, when the model last retrained, and the before and after numbers from `results/learning.json`.
12. Page 6, Audit trail: an append-only table where each row carries the hash of the row before it. `python3 -m src.approval verify` proves no row was changed.
13. Put all database code in `src/approval/store.py` with plain functions, so the tests, the API and A3 share it. A3's learning job reads SQLite directly and never needs the web app running.

**Done when**

- `python3 -m pytest -q tests/test_dashboard_store.py` passes: a note is saved on Enter, no action runs without approval, a changed row breaks the chain.
- `python3 -m pytest -q tests/test_api.py` passes: the API saves a verdict and note, and refuses a verdict that is not one of the fixed choices.
- Live mode starts on trial data with two commands written in `dashboard/README.md`, and every page loads.
- `npm run build` in `dashboard/` succeeds in demo mode, and the Vercel link is posted in the issue.
- Screenshots of the six pages are saved to `final-submission/figures/`.

### K4 · Assemble, check against the rubric, and build the hand-in pack

- **Layer:** L5
- **Needs first:** L4 and every section file
- **Claude usage:** medium
- **Files you may change:** `final-submission/` (built files), `final-submission/README.md`

**Steps**

1. You are the only person who commits built files (`.docx`, `.pdf`). Everyone else commits text and code, so binary files never clash.
2. Build the report. No `PENDING` may remain. Read it start to finish for one voice and plain English.
3. Check it against the rubric line by line: header, abstract, introduction, literature survey, formulation and data, results, conclusions, references in APA.
4. Check the two-numbers rule: results on simulated data and on real files are reported apart. If no real file was read, say so in one sentence.
5. Write the abstract last, from the final numbers.

**Done when**

- The report builds with zero `PENDING` and zero citation mismatches.
- A rubric checklist with a tick or a note per line is in `final-submission/README.md`.

## Atharva Soundankar (Max)

### A1 · Bring the review fixes into the matcher on main

- **Layer:** L1
- **Needs first:** nothing
- **Claude usage:** medium
- **Files you may change:** `src/matcher/`, `src/scorecard/metrics.py` (break-outcome metrics only; Yash reviews), `tests/test_m2.py`, `tests/test_core.py` (new tests only)

**Steps**

1. Read `docs/handoff/PLANNING_THREAD_CONTEXT.md`, Sections 1 and 2. Do not merge the branch `fixes/review-six-points`; it is stale and clashes. Re-apply its two code changes on today's `main`.
2. Field comparison after pairing (`src/matcher/compare.py` on that branch): every automatic match is either clean or matched with differences.
3. The stated limit counts exact-rule matches as well as model matches when the threshold is chosen. Keep the fixed-sequence method you added.
4. Scorecard: report matched clean, matched with differences, and where each planted break ended up, including how many passed as clean.
5. Tighten the price check: the sandbox run let three small price breaks pass as clean because the allowance was wider than the rounding. Compare against the decimals the broker actually printed.

**Done when**

- `python3 run_all.py` and `python3 run_m2.py` still run.
- `python3 -m pytest -q` passes, with new tests for the comparison and the limit.
- `results/` shows the clean and with-differences split.

### A2 · Stage 3 matcher pipeline and baselines

- **Layer:** L1 on trial data; L3 on the full pack
- **Needs first:** A1; the matcher pack (L2) for the full run
- **Claude usage:** large
- **Files you may change:** `src/matcher/` (add `stage3.py`), `run_stage3.py` (new), `tests/test_stage3_matcher.py` (new), `results/stage3_<profile>.json`

**Steps**

1. `docs/handoff/sandbox_stage3.py` is a working first version to start from; `docs/handoff/PLANNING_THREAD_CONTEXT.md`, Section 2, says how it ran and what it found. Read data only through `src.ingest.readers.read_stage3` and labels only through `src.scorecard.labels` for the train and cal splits. Never open `key/`, never import `src.notegen`, never read `src/notegen/breaks.py`.
2. Do not use record ids or the venue trade id as features. A test must prove it.
3. Use four parts by date: fit, calibrate, choose the threshold, validate. All inside train and cal. The test split is not yours to score.
4. Three methods side by side: exact rules; exact plus tolerance rules; exact plus LightGBM with the stated limit and the doubt rule.
5. Run on each difficulty profile. The question to answer for RQ2: on hard data, does the threshold move above the bottom of the grid, and do the rules start making wrong matches while the limit holds?
6. Stretch, only if the stretch switch (h) is on: pair one broker line with several of our fills.
7. Provide one entry point for the final test: `src.matcher.stage3.predict(run, split)` returning matches and statuses.
8. Write the output files in Section 4b for every run, so the dashboard, the safety net and the learning job can read them.

**Done when**

- `python3 run_stage3.py --run trial --profile hard` writes the results file.
- The results name the threshold chosen and whether the limit binds, for each profile.
- The no-forbidden-features test passes.

### A3 · Learning from the clerk's verdicts, triage on Stage 3, then freeze the matcher

- **Layer:** L3
- **Needs first:** A2 on the full pack; K3's `feedback` table; Y2's simulated clerk
- **Claude usage:** large
- **Files you may change:** `src/matcher/learn.py` (new), `src/matcher/triage.py`, `run_learning.py` (new), `results/learning.json`, `results/stage3_triage.json`

**Steps**

1. Read Section 2c first. The system learns from the clerk's fixed-choice verdicts. The free-text note is stored with the verdict and shown to the next clerk; it is not fed to the model as it is.
2. `python3 run_learning.py` reads new verdicts from the `feedback` table, adds them as labelled pairs, refits the scorer and the calibration, and chooses the threshold again.
3. Guard rail: the new model replaces the old one only if it passes the stated limit on the calibration days and does not pair fewer records on the validation days. Otherwise the old model stays and the run says why. Retraining is a batch job a person starts; nothing changes while the clerk is working.
4. Guard rail: a verdict that contradicts an earlier verdict on the same pair is held for a second person and not used.
5. Experiment, inside train and cal only: treat one counterparty as new, so all its records go to the clerk. Feed the simulated clerk's verdicts in rounds (for example 100, 300, 1,000 cases) and plot how the share paired automatically for that counterparty grows, with the wrong-match count at each round. Repeat with a clerk who is wrong 5% of the time.
6. Triage on matched-with-differences pairs: name the break type or say Not sure, against the plain-rules baseline. Verdicts of the kind "real break of this type" and "false alarm" are its new labels.
7. When the numbers are in, stop changing the matcher. Ask Harsh to tag the merge commit `matcher-frozen`. After the tag, only Yash touches the test split.

**Done when**

- `results/learning.json` shows the learning curve and the wrong-match count per round, for a careful clerk and a 5%-wrong clerk.
- A test proves a model that fails the limit is not promoted.
- The tag `matcher-frozen` exists on `main`.

### A4 · Formulation and Results sections

- **Layer:** L3 for the text; L5 for the final numbers
- **Needs first:** K2 for the build; A2 and A3
- **Claude usage:** medium
- **Files you may change:** `final-submission/sections/4-formulation.md`, `final-submission/sections/5-results.md`, `3-model-and-methodology/README.md`

**Steps**

1. Formulation: the three answers; the selective-risk limit and how the threshold is chosen; the doubt rule; the field comparison; triage; learning from the clerk's verdicts; the safety net and the approval gate in one short paragraph each (ask Harsh and Krishna for two sentences).
2. Results: one table per research question, filled by placeholders only. Say for each result which split it is from.
3. Be exact about what was shown: if the limit never binds on some profile, say so. Keep the validation results and the single locked-test result in separate tables.
4. State who wrote what, including that AI coding tools drafted code and that one person's tool reviewed another's.

**Done when**

- Both files build with no hand-typed number.
- Every claim in Results points to a row in a results file.

## Yash Petkar (Pro)

### Y1 · Review the hard-data switches, set the hold-outs, build the full set, share the pack

- **Layer:** L2
- **Needs first:** H2 merged
- **Claude usage:** small
- **Files you may change:** `config/notegen.local.yaml` (never committed), `2-data/README.md`

**Steps**

1. Review Harsh's pull request for H2 by running it, not by reading every line: `python3 -m src.notegen --run trial --profile hard`, then the tests.
2. Choose the hold-outs yourself in `config/notegen.local.yaml`: one break type, the layouts, the counterparties. Do not commit the file and do not tell Atharva.
3. Run the full hard set in your own terminal, not through Claude: `python3 -m src.notegen --run full --profile hard --confirm-full`. Also build `medium`. This uses your laptop, not your Claude plan.
4. Check `key/checks.json` shows every check passing.
5. Build the pack with `python3 -m src.notegen.pack --run full`, upload the zip to the team's shared drive, and post the link and the file's SHA-256 in this issue. Do not put data on GitHub.

**Done when**

- The link and the checksum are posted in the issue.
- Issue #6 is closed with a pointer to this one.

### Y2 · The simulated clerk: a stand-in person for the experiments

- **Layer:** L1
- **Needs first:** nothing
- **Claude usage:** small
- **Files you may change:** `src/scorecard/clerk.py` (new, about 60 lines), `tests/test_clerk.py` (new)

**Steps**

1. The experiments in H3 and A3 need a person's verdict on thousands of cases. This small function gives the verdict a careful clerk would give, by looking it up in the answer key. It lives in the scorecard because only the scorecard may open the key.
2. `verdict(pairs_or_records, run, split, error_rate=0.0, seed=...)` returns the fixed-choice verdicts used by the dashboard. `error_rate` makes the clerk wrong on that share of cases, chosen by the seed.
3. It answers for the train and cal splits only. For the test split it raises the same error the label door raises.
4. It writes rows in the same shape as the dashboard's `feedback` table, with the clerk named `simulated`, so the report can always tell simulated verdicts from a real person's.

**Done when**

- `python3 -m pytest -q tests/test_clerk.py` passes: right answers at error rate 0, about 5% wrong at 0.05, refusal on the test split.

### Y3 · Stress profiles and the one locked-test run

- **Layer:** L4
- **Needs first:** the tag `matcher-frozen`
- **Claude usage:** small
- **Files you may change:** `run_final_test.py` (new, about 40 lines), `results/final_test.json`, `results/stress_<profile>.json`

**Steps**

1. Write a thin script: check out the tag, call `src.matcher.stage3.predict(run, "test")`, score it through `src.scorecard` with `final=True`. No matcher logic in this file.
2. Run it once on the full hard set, in your own terminal. Commit the result whatever it shows. Do not run it a second time after seeing the numbers.
3. Report held-out counterparties, held-out layouts and the held-out break type as separate rows.
4. Reduced stress test for RQ5: the same frozen matcher on `easy`, `medium`, `hard` and the T+1 slice. Six scenarios with the three hold-out rows, not twelve. Say so in the result file.

**Done when**

- `results/final_test.json` is merged, with the commit hash of the tag inside it.
- The pass rule is applied as written: the observed share of wrong matches and its upper bound are within the limit, or the file says they are not.

### Y4 · Data section, and close out the second domain (pull request #14)

- **Layer:** L1 for the pull request; L3 for the text
- **Needs first:** K2 for the build
- **Claude usage:** small
- **Files you may change:** `final-submission/sections/3-data.md`, `final-submission/sections/appendix-second-domain.md`, `src/payoutsim/`, `tests/test_payoutsim.py`

**Steps**

1. Pull request #14 was merged whole on 12 December, as the new base. No new matcher work on payouts in these two days. The payouts result that already exists stays in the appendix, labelled "easy data, preliminary".
2. Data section: keep it short and reuse text you already have in `2-data/README.md` and the Stage 3 data report. Ask Claude for edits to that text, not for a new section.
3. Cover: the real records we studied (about 8,000 trade details from Angel One and about 3,000 from Zerodha, used for structure only, kept off GitHub); the public facts; how the practice data is built; the break types and harmless differences; the difficulty profiles; splits and hold-outs; how the answer key is kept from the matcher; the simulated clerk.
4. State plainly what is simulated and what the simulator cannot show.

**Done when**

- Pull request #14 is merged.
- Both files build into the report.
- No real name, account number or client ID appears.

### Y5 · Run the agent bench with a local model

- **Layer:** L1
- **Needs first:** Ollama installed with a local model that supports tool calling (pull request #14, which brings the agents, is merged)
- **Claude usage:** small
- **Files you may change:** `results/agent_bench_ollama.json`, `results/agent_bench_ollama.md`

**Steps**

1. The agent pipeline (`src/agents/`) has so far been run only with rule-based stand-ins (plain rules, no model). This task runs the same agent bench with a real local model.
2. In your own terminal, not through Claude: install Ollama, pull a model, then run `python3 -m src.agents.bench --model ollama --ollama-model <name>`.
3. Commit the two results files whatever they show, and name the model in the pull request.
4. Results from stand-ins are always labelled "rule-based stand-in, no model". This result is labelled with the model's name.

**Done when**

- `results/agent_bench_ollama.json` and `.md` are merged.

## 8. When something goes wrong

- Blocked for more than 30 minutes: comment on your issue, tell Harsh, and take your next unblocked task.
- A gate slips: Harsh decides what to cut, in this order: the stretch tasks, the `medium` profile, dashboard pages 4 and 6, the second-domain appendix. RQ2 on hard data and the safety net are never cut.
- Stretch, only when all your own tasks are merged: (S2) switch (h), one broker line for several fills. Ask Harsh before starting one.
- A result is disappointing: report it as it is. A stated limit that holds while plain rules fail is the result we hope for; a limit that never binds is still an honest result.
