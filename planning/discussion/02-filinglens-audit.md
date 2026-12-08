# 2. Audit of the earlier repo (FilingLens): 44 / 100

**Harsh asked:** we will be discussing everything in detail and then finalising what we will build, but before doing that i need you to do a deep analysis and dissection of the work done in this repo https://github.com/krish2105/filinglens.

check what this repo is talking about, judge it critically, score it out of 100 in detail to the point with reasoning on how strong it is, how related it is to topic, how well it is built, how well can this solution be built, how much does it solve the problem in real world, how good is it to be able to pitch to big companies, how well has the research done for creating these documents based on our topic.

make sure you make no changes in the repo or any document of the repo. just read everything and brainstrom and answert he questions i have asked.

**Claude answered:**

I read the whole repo: every document, the code, tests, CI, task list, research report and notes, and the course outline inside it. I only skimmed the 60 KB 3D mockup page and the image-generation prompts. Nothing in the repo was changed; `git status` is still clean. I couldn't run the tests here because the permission was declined, so the code verdicts come from reading it plus the team's own logged results.

## What the repo is

**FilingLens** is the AI in Finance (MAIB AI 217) group project of Krishna, Yash, Atharva and Harsh. Harsh owns Stage 3, "Trust", with 11 tasks.

The product answers number questions about company annual reports. A typical question is "what was the change in revenue?" It finds the numbers in a 10-K or a benchmark table, does the arithmetic with exact code, and checks units, period, scale and sign. It refuses to answer when the evidence is incomplete, and every answer goes to a human review queue.

The research claim is that a small fine-tuned model plus these checks makes fewer *confidently wrong* answers than BM25 search or a prompted LLM. It is tested on TAT-QA, a public benchmark of questions over tables and text from annual reports.

**State at the time of the audit (23 November 2026):** one commit, 89 files, about 600 KB, almost all of it planning documents. 0 of 51 tasks are done. No data has been downloaded and no model trained. The running code is a generic starter: 3 fake rows, two formulas and 6 tests.

## Score: 44 / 100

| Area | Score | Why |
|---|---|---|
| Fit to "back office e-clerk in trading" | **5 / 20** | See below. It's back-office document work, not trading. |
| Problem and real-world value | **8 / 15** | Real pain, but mostly solved already for this document type |
| Research quality | **10 / 15** | Very rigorous, but aimed at the wrong domain |
| Technical design | **11 / 15** | The design's strongest part, held back by 3D overreach |
| Build quality today | **3 / 15** | A plan with a placeholder app |
| How buildable the plan is | **4 / 10** | The core can be built; the full scope can't, in the time available |
| Pitch to big companies | **3 / 10** | Reads as a benchmark paper, not a product a bank would buy |

### 1. Fit to the topic (5/20)

This is the biggest problem. FilingLens says it is in the "Operations (back-office)" area, but its user is an *investment research analyst or corporate finance reviewer*, and its input is annual reports.

Nothing in the repo deals with trading operations. I searched every document for settlement, reconciliation, post-trade, trade confirmation and clerk. There are zero hits in the trading sense; the one "reconciliation" mention means reconciling report totals. It has nothing on:
- the trade lifecycle, confirmations or affirmation
- settlement failures, T+1, SSIs (settlement instructions), corporate actions or fee checks
- broker or custodian statements

If the assigned topic really is "back office e-clerk in trading", a critic group or Dr. Guha can fairly ask: where is the trading? The repo's own course audit already admits the weakness: it covers week 12 (back-office automation) and leaves weeks 2–9 (credit, fraud, trading) unserved.

### 2. Real-world value (8/15)

Confident wrong numbers in finance are a genuine problem, and "abstain rather than guess" is a mature, valuable idea. But the chosen document type undercuts it:
- **US 10-Ks already come with machine-readable numbers (XBRL).** The plan itself uses XBRL as the answer key for its SEC test set. That shows the hard extraction problem barely exists for these documents. The real pain lives in documents without XBRL: broker confirmations, custodian statements, private-company PDFs.
- **TAT-QA hands the model the right table and paragraphs.** Real work means searching full documents. The research report notes this gap but doesn't solve it.
- Big data vendors already sell extracted financials.

So it solves a real problem in a setting that is mostly already served.

### 3. Research quality (10/15)

On rigor this is unusually strong for student work:
- primary sources, with checksums of the downloaded files
- every claim labelled VERIFIED, ASSUMPTION or ESTIMATE
- a leakage finding: 35 test paragraphs appear verbatim in the training data
- realistic GPU-hour estimates and a sound statistics plan (3 seeds, bootstrap, McNemar)

Its regulation section is current. I spot-checked SR 26-2: it was issued April 17, 2026 and supersedes and replaces SR letter 11-7, and generative and agentic AI are excluded from formal scope, exactly as the repo says.

Where it falls short:
- **Relevance.** About 40 KB of research is the 3D frontend stack and about 34 KB covers credit, fraud and trading datasets the team then dropped. There is zero research on post-trade operations, settlement data, message formats (SWIFT/ISO 20022, FIX) or the vendors in that space.
- **No user or market research.** `GO_TO_MARKET.md` is a generic template; there are no interviews and no buyer evidence.
- **Contradictions.** One document says TAT-QA has non-commercial terms; another says CC BY 4.0 with none.

### 4. Technical design (11/15)

Good ideas worth keeping:
- clear data contracts between the four stages
- "the model never does arithmetic": a `Decimal` calculator does
- pass/fail checks for unit, period, scale and sign
- calibrated abstention
- an LLM agent that can only flag answers, never approve them
- an append-only audit trail, and "no number in a report unless it comes from a saved run"

Weaknesses:
- The headline feature is a **3D globe ("Orbit Desk") and a 3D PDF page stack ("Evidence Atlas")**, pinned to exact bleeding-edge library versions. It's eye candy that doesn't support the research claim. The team's own research report says breadth is the main threat.
- Week 12 of the course is about *LLM agents* for back-office work, but the LLM here is a side feature.

### 5. Build quality today (3/15)

- The API serves 3 fake records. `domain.py` has two formulas with known bugs, per the team's own audit: text input crashes with an unhandled error instead of being rejected cleanly, and a tiny negative margin comes back as "-0.00".
- The front-end is a single-page starter where several sidebar tabs show the same screen.
- CI and the task tooling are tidy.
- The docs are stale and contradict each other. The README still says "solo builder, five products, 20 hours/week shared", because it was generated from a template kit and only partly updated. `CURRENT_STATE.md` says "not a git repository".

### 6. How buildable it is (4/10)

- **The ML core is buildable:** about 11–33 GPU-hours on free Kaggle is realistic.
- **The full plan is not.** At about 4 hours per person per week, roughly 160 person-hours total, it includes:
  - 51 tasks
  - 2 encoders × 3 seeds
  - 100+ hand-checked SEC questions
  - ONNX INT8 export
  - a local LLM agent
  - a user study
  - two 3D views with no open-source precedent, plus deployment

My expectation: the TAT-QA experiment and a basic review UI land; the SEC set, user study, agent and 3D Atlas are at real risk.

There is also a course risk. The prototype (35% of marks) is mapped to outcomes A–D, and the team has dropped B–D without the instructor confirming that's allowed.

### 7. Pitch to big companies (3/10)

Big banks don't buy "lower confident-wrong rate on TAT-QA". They buy fewer failed settlements, hours saved per day, and audit readiness. The trading back office is a live market: Duco reports that 12 banks and financial institutions cut manual post-trade reconciliation work by an average of 76% in production trials using its agentic AI tools. (Note: the 76% figure is Duco's own claim. The later documents label it as vendor-reported; say so whenever it is quoted.)

FilingLens doesn't speak that language: it has no ROI metric, no integration story, and no clear buyer (it names a research analyst while claiming to be back office).

## Bottom line

As a student research plan it's well organised and honest. As an answer to "back office e-clerk in trading" it's largely off-target. As a product it's mostly unbuilt, and its 3D ambitions threaten its own core.

What *is* valuable is the **trust layer**: deterministic checks, abstention, human approval, the audit trail and the contract discipline. That part carries over almost one-to-one to a trade-reconciliation e-clerk: statements in → match → check/classify breaks → human review.

The FilingLens repo itself is not copied into this package. It was read only and never changed.
