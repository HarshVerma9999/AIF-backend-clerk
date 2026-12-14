# Introduction

Every trade a firm makes is recorded twice: once in its own books, and once in the confirmation the broker sends back. Before the trade settles, someone in the back office has to pair each confirmation with the firm's own booking and check that the instrument, side, quantity, price, dates, fees and account agree. A pair that does not agree is a *break*, and a break that is not found in time becomes a failed settlement, a fine or a wrong position. This work is still done largely by clerks with spreadsheets and fixed matching rules (Fleming & Garbade, 2005).

## Why now

The time for this work is shrinking. The European Union moves securities settlement from two business days to one (T+1) on 11 October 2027 (ESMA, 2026), and the UK has announced the same date (CSSF, 2025; Accelerated Settlement Taskforce, 2024). A clerk who used to have a day to clear the break queue will have a few hours. Late matching and errors in settlement instructions are already among the main causes of failed settlements (ECSDA, 2023; Swift, n.d.).

Automation is the obvious answer, but it carries a specific danger. A matcher that pairs two records that do not belong together hides a break instead of finding it, and nobody looks at a pair the system has already called matched. **A wrong automatic match is the worst error this kind of system can make.**

## Who it is for

The prototype is meant for the back-office team that matches broker confirmations for EU and UK cash-equity trades: the clerks who work the breaks, and the operations manager who has to answer for every automatic match.

Today such a team has three options. It can do the work itself with spreadsheets and rules. It can hand the work to an outsourcing firm, which in effect sells more people. Or it can buy a matching platform from a software vendor, and vendors now announce AI agents that triage exceptions (A-Team Insight, n.d.; Deutsche Bank, 2026). In the public material we checked in November 2026, none of these offers stated a limit on the share of automatic matches that are wrong, or said how such a limit would be measured. This project does not compete with them as a product; the course gives no marks for one. It asks a research question that the offers we found leave open: can a matcher state such a limit in advance, and show every day that it holds?

## What we built

This project builds a prototype back-office clerk, working name *Counterfoil*, for cash equities and FX trades under EU and UK rules. It is built on three rules:

- **Three answers.** Every record ends as *Matched*, *Not matched* or *Not sure*. When the system is in doubt, the answer is Not sure, and the case goes to a person.
- **A stated limit.** The share of automatic matches that are wrong must stay below a limit chosen in advance, 1 in 1,000, and the system must be able to show that it does.
- **A person approves.** Plain code makes every decision that counts: matching, arithmetic, thresholds and deadlines. Any action that leaves the system, such as a message to a broker, runs only after a named person approves it, and every step is written to a tamper-evident audit trail.

## Research questions

The proposal set five research questions. The primary one is **RQ2**: *can a calibrated pair scorer with a selective-risk threshold keep the share of automatic matches that are wrong below a limit chosen in advance, while sending fewer cases to people than exact rules alone?* The secondary questions are:

- **RQ1:** reading trade documents into records;
- **RQ3:** triage of breaks into real ones and false alarms;
- **RQ4:** investigation by a tool-using agent checked by a verifier;
- **RQ5:** the behaviour of the whole system under stress.

In class we were also asked a question the proposal did not cover: *if the system says Matched and is wrong, how would anyone find out?* This report adds three safety nets that look for wrong automatic matches after they are made, and an experiment on them.

## Scope and what was cut

In the last two days the team reduced the scope and recorded the cuts in DECISIONS.md. Each cut is stated here and again where its results would be.

- **RQ2** is run in full on three difficulty profiles of simulated data: easy, medium and hard. The hard profile removes the shortcuts that made the first data set too easy, such as an order reference and an execution time shared by both sides.
- **Wrong automatic matches:** the three safety nets are built and tested on the same three profiles.
- **RQ3** is run on the same data, but the validation days hold too few break cases to answer it.
- **RQ4** is run with rule-based stand-ins, and once with a local language model (qwen2.5:7b) on {{demo_summary_model.agents.bench.cases|int}} cases, where the model did worse than the plain rules.
- **RQ5** is reduced from twelve stress scenarios to six.
- **RQ1** is cut to a note: no document model was trained.
- **Learning from the clerk:** the clerk's verdicts and notes are stored, and a guarded retraining job that a person starts is built.

All results are on simulated data. No real platform file was read.

Section 2 surveys the literature. Section 3 describes the data, and Section 4 the method. Section 5 reports the results, and Section 6 answers the research questions and states what the prototype cannot yet show.
