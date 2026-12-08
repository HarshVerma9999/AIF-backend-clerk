# 11. The rounds that produced documents, decks, designs and the vault

For these rounds the real answer is the thing that was made. This file gives Harsh's request word for word, what was made, where it is in this repo, and the notes that came with it.

Two honest limits of this record:
- Files 01 to 10 hold Claude's chat answers in full. For the rounds below, the chat reply was a short hand-over note, so only its main points are kept here. Nothing of substance is lost, because the full content is in the documents themselves.
- Spelling in Harsh's messages is left as he typed it.

---

## A. The 5-minute approval deck (23 November)

**Harsh asked:** give me a 5 minutes deck which explains our entire idea and what we are trying to do. it should HIGHLIGHT where our main topic is being covered exactly and then on top of it what other aspects are going to be built. and then what the entire project is all about

**Made:** a 9-slide deck with speaker notes, about 5 minutes. In this repo: `decks/approval-deck/`. Live: https://claude.ai/artifact/2gSES9sHDumhnkL46NFiNn

How it flows:
1. Cover: E-Clerk, with the assigned topic named.
2. The problem: four steps after a trade, with the checking step marked as where things break, plus two sourced facts (T+1 on 11 Oct 2027; EU penalties over €70m a month).
3. Where our topic sits (the key slide): an amber "core topic" panel, Read → Match → Diagnose → Draft fix → Human approves, with four add-ons underneath.
4. The core, step by step: Reader, Matcher, Detective, Assistant.
5. Signature rule: "Never confidently wrong".
6. Built on top: the four add-ons, each tagged with the course outcome it links to.
7. How we prove it: the simulator and the tests.
8. The whole project: must, should, could, won't, and the $0 stack.
9. Milestones and four questions for Dr. Guha.

Notes that came with it:
- Outcome A is shown as fully covered and B to D as partly covered, and slide 9 asks Dr. Guha if that is acceptable.
- CFD brokers appear as a "phase 2 market".
- Krishna's surname "Mathur" was taken from the old repo's commit history. Check it.
- The cover's name order was later edited in the live deck (Harsh first). This repo holds that edited version.

## B. The one-page explainer (23 November)

**Harsh asked:** now i want a single page explanation doc which tells in extremely easy manner what we are trying to build and solvwe

**Then:** can you send it in pdf or word

**Made:** a plain-English doc, then a one-page PDF and Word file. In this repo: `planning/one-page-explainer/`. Live: https://claude.ai/artifact/TSFXLVwY5iPxJaAAaceYaE

Notes that came with it:
- The live doc exports to three pages, so the PDF and Word file were rebuilt as one compact A4 page at 11 pt with normal margins. Words were cut, not shrunk.
- Cut from the one-page version: the opening line "Every trade has to be checked after it is done…" (its "by hand" point moved into the next sentence); the "like a flight simulator for the back office" comparison; the line "If time runs short, we cut extras, never the core"; and a few shortened phrases.
- A line under the title gives the course, topic and date.

## C. The 4-slide Dean deck (24 November)

**Harsh asked:** if we create a 4 page deck. 1st page will be the problem and causes 2nd page will be how we are solving it 3rd page is how and where we will be adding AI applications 4th page will be future improvements/ possible additions

**Made:** 4 slides with speaker notes, about 4 to 5 minutes. In this repo: `decks/dean-deck/`. Live: https://claude.ai/artifact/ERM5xM3iQJiC5Uy8QFGyzk

1. Problem and causes: messy document formats, small data errors, manual tools, problems found too late; plus the two sourced facts.
2. How we solve it: the five-step loop, the "never confidently wrong" rule, and the simulator.
3. Where AI is applied: a table of six steps with the AI technique for each. Two rows are highlighted as upgrades added after the first plan: the stated limit on wrong matches (conformal prediction) and the AI investigator with rulebook search (RAG).
4. Future improvements: six more AI ideas and three ways to grow the product.

Notes that came with it:
- Slide 2's footer cites Duco's "76% less manual reconciliation work in trials at 12 banks". That is the vendor's own claim, so call it a reported result if anyone asks.
- After the "validate unseen layouts" answer (file 08), Harsh said "yes update it" and the wording was changed to "held out from training".

## D. Due diligence and the high-level AI plan (24 November)

**Harsh asked:** also my team wants high level AI application on this project and so it is demanded from the dean. do a due dilligence and think over it sincerely. brainstorm, read forums and go through various public portals which show this problem in real world and come up with ideas which can be solved by AI and how can we make this into a high level AI project and solve real world problems

**Made:** a sourced document with one architecture diagram. In this repo: `planning/due-diligence/`. Live: https://claude.ai/artifact/5Ath7XdJwtWQbXdVwEgoHJ

It covers: the problem in the real world, root causes, where AI solves it, the recommended architecture, what makes it high-level AI and how we prove it, risks and what we must not claim, and sources.

## E. The product blueprint: SaaS and VC-ready MVP (24 November)

**Harsh asked:** ok give me a set opf functions and what different features we need to build to make it a SaaS and an MVP for a VC fund . go full bananas and do hardcore brainstroming and go to your full potential i need to make this work and build it and we can plan it in phases . first lets see what we are really different that others .

**Made:** the main blueprint document with two diagrams (product map, roadmap). In this repo: `planning/blueprint/01-product-blueprint.*`. Live: https://claude.ai/artifact/SuwMykseWZCouGQVsDxSMv

It covers: where we are really different, who we sell to first, the seven product functions (Connect, Understand, Match, Triage, Investigate, Resolve, Prove), engine features, SaaS features, pricing and running cost, the "full-bananas" ideas, the MVP for a VC fund, the demo story, proof numbers, investor questions, phases 0 to 4 with gates A to D, and the decisions the team must make.

## F. Agents, terminal, live data, the Obsidian vault and the screen designs (24 November)

**Harsh asked:** ok so now i have two things in mind .

1. can we make this into and agentic ai workflow and create a mindgraph  using obsidian a
2. we need to create a plan as we will be working ona group of 4 i.e Yash, Harsh, krishna and atharva .
3. after we have all the discusion we need to create a 3 page ppt explain 1st our problem and what exactly the gap , 2nd the solution and what can be done thats not avalable right now in the market., 3rd the furture enhancements .

For now leave the points 2 and 3 but keep in mind so later we can be used . first lets do some more hardcore brainstroming   and how does or website , SaaS ,MVP. UI looks and what can be added ar can we have some like live data also like the bloomberg terminal . also use all the avalabe skills and pluggoings that will. be required and i give you full permission and free hand . go bananas. gop to your fullest potential and work . give us the ultimate resiults .

**Made:**
- A second blueprint tab, "Agents, terminal and live data", with the agent-path diagram: `planning/blueprint/02-agents-terminal-live-data.*`
- Four screen designs (live terminal, case view, trust and replay, website): `design/`. Live: https://claude.ai/artifact/GimaUoA8xUrugHBJE4rnRW
- The Obsidian vault, the mind graph of the whole project: `vault/`

Main points:
- Agentic workflow: yes. Agents read, investigate and draft. Matching, arithmetic and sending stay plain code. A person approves every action. "Agents think, code decides, people approve."
- Build it with LangGraph, Ollama (local model), Pydantic, one MCP tool server and SQLite. All free.
- Live data: the live data that matters is the customer's own flow of trades, cash and files. Market prices play a small part, and data licences are the trap to avoid.
- "Counterfoil" on the screens is a working name. A quick web search showed no obvious clash, which is not a trademark check.
- Parked, as Harsh asked: the work plan for the four people, and the 3-slide deck.

## G. The data plan: real and synthetic (24 November)

**Harsh asked:** ok so now i want to o=know more about teh dat part where can we find the dat a real dataset of how the template looks and how does it work . and what actual practical things are used in theri offices .  my idea is a mix of both real dataset and a synthentic one . brainstrom and discuss how to do it

**Made:** a third blueprint tab, "Data plan: real and synthetic", with the data-mix diagram, plus 22 new vault notes: `planning/blueprint/03-data-plan-real-and-synthetic.*`

Main points:
- Nobody publishes real trade breaks. Only sets with planted (made-up) breaks were found.
- So the data comes in four layers: real public facts, simulated trades with an answer key, real files we make ourselves from demo accounts, and a partner's files later through a four-step ladder (header rows, blanked documents, a totals-only script, shadow mode).
- Two sample records were checked with real parsers and are in `data/samples/`.
- Flagged as not confirmed: Dukascopy's data terms; the FCA COBS 16A.3 page and the Article 59 page could not be opened to check line by line; one DTCC row rests on a search extract.

Two questions were asked at the end: which platform the contact's firm uses, and which order to work in.

## H. The two decisions (24 November)

**Harsh answered:**

1. MT5
2. go with your pick

**What that settled:**
- **Platform:** MetaTrader 5. Its history report is the first platform format the product reads.
- **Order of work:** shares stay the main course story. MT5 demo files are the first real test.
- One piece of the broker pack moved into Phase 0: reading an MT5 history report.
- Step-by-step MT5 demo instructions were added to the data plan ("Making the MT5 demo files") and to the vault.

Flagged with it:
- The MetaTrader steps were taken from help pages and guides. They were not run here.
- A demo report is the trader's view. The back office works in MT5 Manager or a database, so ask the contact for the header rows of those reports.
- The older decks and the one-page explainer still say "simulated data" only. Updating them was offered and is still open.

## I. This hand-off package (24 November)

**Harsh asked:** ok now create a  zip of whatever discussion we had  so i need to give yo claude code and yash will create a github repo . include all the things and dont miss any things all of it including images etc all the things .

**Made:** this repo folder.
