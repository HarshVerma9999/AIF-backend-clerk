# Counterfoil: an AI back-office clerk for trade reconciliation

An AI clerk that checks every trade after it is done, finds and explains every mismatch (a "break"), and drafts the fix for a person to approve. It says "not sure" when it is not confident, and its wrong matches are held under a limit we state in advance.

| | |
|---|---|
| **Course** | AI in Finance (MAIB AI 217), S P Jain School of Global Management, Dubai |
| **Faculty** | Dr. Debashis Guha |
| **Focus area** | Back-office automation with AI |
| **Team** | Harsh Verma, Krishna Mathur, Atharva Soundankar, Yash Petkar |
| **Status (12 December 2026)** | Layer L0 done: the two-day plan is on `main` ([`MASTER_INSTRUCTIONS.md`](MASTER_INSTRUCTIONS.md)). Layer L1 (foundations) under way: pull request #14 (the engine, payouts, agents and audit trail), A1, the first two A2 phases and K2 are merged. Milestone M1 is built and the interim submission is frozen in `interim-submission/`. Whole project due 13 December 2026, 23:59 Dubai time. |

"Counterfoil" is a working name. No trademark check has been done.

## The three main sections

Each has its own folder and its own page, with one owner.

| # | Section | Open this | Owner |
|---|---|---|---|
| 1 | **Literature survey** | [`1-literature-survey/`](1-literature-survey/) | Krishna Mathur |
| 2 | **Data** | [`2-data/`](2-data/) | Yash Petkar |
| 3 | **Model and methodology** | [`3-model-and-methodology/`](3-model-and-methodology/) | Atharva Soundankar |

The Introduction, the business and financial context, and the practitioner review are owned by Harsh Verma. They are in the proposal: [`proposal/`](proposal/).

## The problem

After every trade, a bank or broker must confirm that its own record matches what the other side says. Much of this is still done by hand in spreadsheets, email and phone calls. In the EU and the UK, the time to find and fix a mismatch halves when settlement moves to one day (T+1) on 11 October 2027. A break that is not fixed in time means a failed trade and a penalty.

AI can take on part of this work. The danger is a matcher that pairs two different trades with confidence, because that hides a real break until it fails.

## What we are building

One system with seven jobs:

| # | Job | What it does | How |
|---|---|---|---|
| 1 | Connect | Brings in emails, files and platform reports | AI agent sorts each item |
| 2 | Understand | Turns messy documents into clean records | Document AI we fine-tune ourselves |
| 3 | Match | Pairs each record with our own | Machine learning with a stated error limit |
| 4 | Triage | Names each break, ranks it by money and deadline | Classifier |
| 5 | Investigate | Finds the cause | AI agent with read-only tools, checked by a second agent |
| 6 | Resolve | Drafts the fix; a person approves | AI agent that can draft and cannot send |
| 7 | Prove | Records every step; replays any past day | Plain code |

Three rules shape the design:

- **Three answers:** Matched, Not matched, or Not sure. Not sure always goes to a person.
- **Agents think, code decides, people approve.** Matching and all arithmetic are plain code or small trained models.
- **Everything is recorded** and can be replayed.

## Research questions

| Question | What we ask |
|---|---|
| RQ1 (reading) | Can a layout-aware document model extract trade fields from confirmations in layouts it never saw in training more accurately than fixed templates and a prompted local language model? |
| RQ2 (matching with a stated limit) | Can a calibrated pair scorer with a selective-risk threshold keep the share of automatic matches that are wrong below a limit chosen in advance, while sending fewer cases to people than exact rules alone? |
| RQ3 (triage) | Can a classifier separate false breaks (timing differences, reference-data gaps) from real ones and name the break type, and does it answer "not sure" when it meets a break type it was never trained on? |
| RQ4 (investigation) | Does a tool-using local language-model agent, checked by a verifier, find the planted cause of a break more often than reply templates or a single prompt without tools, with zero unsafe actions and zero instructions obeyed from hostile documents? |
| RQ5 (system) | Does the whole pipeline survive twelve stress scenarios with wrong automatic matches kept within the stated limit and nothing silently dropped, and how far do its scores on simulated data carry over to real platform files? |

**RQ2 is the primary question.** The others are secondary. If time runs short, effort goes to RQ2 first.

## Who does what

| Member | Section overseen | Builds |
|---|---|---|
| Harsh Verma | Introduction | Problem, business and financial context, regulation (EU and UK T+1, CSDR), practitioner review |
| Krishna Mathur | Literature survey and References | The survey, the gap table, the APA reference list |
| Atharva Soundankar | Formulation | The matcher, calibration, triage, investigation agents, approval gate |
| Yash Petkar | Data and evaluation design | The simulator and break planter, hold-outs, baselines, stress scenarios |

Yash plants the breaks and Atharva writes the matcher, so the matcher is never tuned to its own answer key.

## Milestones

The last two days are planned in layers ([`MASTER_INSTRUCTIONS.md`](MASTER_INSTRUCTIONS.md), Section 3). A layer is done when its gate is true. The targets are a guide; the gates are the rule.

| Layer | Name | Gate | Target (Dubai time) | Status |
|---|---|---|---|---|
| L0 | Set up | The plan is on `main`. Everyone has pulled. | Sat 12 Dec, morning | Done |
| L1 | Foundations | All L1 pull requests merged. | Sat 12 Dec, 16:00 | Under way |
| L2 | Hard data ready | Yash has built the full hard data set and shared the matcher pack. | Sat 12 Dec, 22:00 | Not started |
| L3 | Results on training and calibration days | Stage 3 results merged. Matcher frozen with the tag `matcher-frozen`. | Sun 13 Dec, 13:00 | Not started |
| L4 | The locked test, once | Yash has scored the frozen matcher on the locked test split one time and merged the result. | Sun 13 Dec, 17:00 | Not started |
| L5 | Report, deck, hand-in | Final report and deck built from the results files and checked against the rubric. | Sun 13 Dec, 23:59 (deadline) | Not started |

Milestone M1 (simulator, locked test set, scorecard, rules baseline) was finished for the interim report. The later milestones in the proposal are replaced by these layers.

## How the course marks this

Four pieces, 25% each: the proposal, an interim report, a final report and an oral presentation. The written pieces follow one structure: Title, Abstract, Introduction, Literature survey, Data, Formulation, then Results and Conclusions in the later reports, and References in APA style. Each member oversees one section and is marked on the whole project and on their own section.

## Tools

All free, all running on our own laptops. No paid API.

Python · LangGraph (agent flow) · Ollama (local language model) · one MCP tool server · Pydantic · scikit-learn, LightGBM, RapidFuzz, SHAP · a small transformer from Hugging Face · SQLite

## Folder map

```
README.md                  this page
CLAUDE.md                  rules for Claude Code and other AI coding tools
DECISIONS.md               what is decided, what is open
LINKS.md                   links to the live online documents, decks and designs

1-literature-survey/       section 1, with the full reference list
2-data/                    section 2, with sample records and a checker
3-model-and-methodology/   section 3, with the pipeline diagram

proposal/                  the proposal as Word and PDF (version 2), and the first drafts
planning/                  the planning documents behind the proposal
  blueprint/               the product plan in 3 parts
  due-diligence/           real-world research on the problem
  discussion/              the whole planning conversation, one file per topic
  one-page-explainer/      the idea on one page
  diagrams/                the five diagrams as pictures
decks/                     the approval deck (9 slides) and the Dean deck (7 slides, with script)
design/                    four screen designs and 17 screenshots
vault/                     Obsidian mind graph: 154 linked notes
tools/                     small scripts that rebuild the vault and redraw pictures
```

## Things to know before you rely on this

- **Nothing is built yet.** Every number in the proposal is a plan, and none is a result.
- **Names.** Early documents and the approval deck say "E-Clerk". That name is too close to eClerx, a real company. Use "Counterfoil" or "our AI clerk".
- **Older documents.** `planning/` was written between 23 and 26 November. Where it disagrees with the proposal or the three section pages, the proposal wins.
- **One leftover in the proposal file.** Table 5 in `proposal/Counterfoil_Proposal_v2` still says "conformal threshold" for M2. It should say "selective-risk threshold", as the section pages here do.
- **Not verified.** The MetaTrader 5 steps have not been run. Some industry figures are vendors' own claims; each is labelled where it appears.
- **The earlier repo** (FilingLens, https://github.com/krish2105/filinglens) was only read and scored. Nothing from it is here.
