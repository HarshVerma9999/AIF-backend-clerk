# E-Clerk: What We Are Building, in Plain English

> Written on 23 November 2026, before the later rounds. It still says "E-Clerk" and "simulated data". The newer plan (working name Counterfoil, real public facts plus simulated trades plus MT5 demo files) is in `planning/blueprint/`. Live doc: https://claude.ai/artifact/TSFXLVwY5iPxJaAAaceYaE

## The problem

Every trade has to be checked after it is done, and today people do most of that checking by hand.

When a bank or fund buys or sells shares or currency, the broker sends a **confirmation**, usually a PDF or an email. A back-office clerk must check that it matches the firm's own record. When something does not match (wrong price, wrong quantity, wrong fee, a missing or doubled trade), it is called a **break**. The clerk chases it in Excel and email.

If a break is not fixed before the **settlement** deadline, when cash and shares actually swap, the trade fails and the firm pays penalties. In the EU these penalties run at more than €70 million a month (ECB, 2023). From 11 October 2027, the EU and UK give firms only one day to settle instead of two (T+1), so there is even less time to fix things.

## What we are building

**E-Clerk** is an AI clerk for the trading back office. It does the boring checking work by itself and hands people only the difficult cases, already investigated, with a fix drafted. This is our assigned topic, the back-office e-clerk in trading, and it is the core of the project.

It works on EU and UK share trades in full, and on currency (FX) confirmations in a lighter form.

## How it works

The e-clerk follows the same five steps a human clerk does:

1. **Read.** It opens each broker PDF or email and pulls out the trade details: what was bought, how many, at what price, with what fees. (AI: a small model we train ourselves.)
2. **Match.** It pairs each confirmation with the firm's own trade record, even when names, IDs or rounding differ.
3. **Diagnose.** When something does not match, it names the problem and shows the evidence side by side.
4. **Draft the fix.** A free AI model running on our own laptop writes a short note for the clerk and a draft email to the broker.
5. **A person approves.** Nothing is sent or changed without a human, and every action is recorded.

## Our special rule: never confidently wrong

The worst mistake a clerk can make is to say two records match when they do not, because then nobody looks at the problem again. So E-Clerk has three answers, not two: **matched** (only when it is very sure), **not matched**, and **not sure, a person should check**. We count how often it wrongly says "matched" and keep that close to zero.

## Extras built on top

Once the core works, we add four smaller tools that link the clerk to the rest of the AI in Finance course:

- **Fail forecaster:** warns which trades are likely to fail before the deadline, and how much money is at risk.
- **Risk and stress view:** shows how much is owed by each counterparty and asks "what if trading doubles, or a broker goes down?"
- **Anomaly watch:** flags typing mistakes (an extra zero), strange prices and duplicate bookings.
- **Fee checker:** compares what each broker charged with the fees agreed.

If time runs short, we cut extras, never the core.

## How we prove it works

Banks do not share real trade data, so we build a **Trade World Simulator**: a realistic practice firm, like a flight simulator for the back office. We plant the mistakes ourselves, so we always know the right answer and can measure accuracy honestly. To avoid fooling ourselves, we test on document layouts and trading partners the AI has never seen, and compare it with simple rules. We also time classmates fixing breaks with Excel versus with E-Clerk, and ask a back-office professional how realistic it looks.

The prototype costs **$0**: everything is free, open-source software that runs on a laptop.

## In one sentence

E-Clerk reads every trade confirmation, matches it to the firm's records, explains every problem and drafts the fix, so the back office works faster, misses less and never hides a problem by guessing, with a person approving every action.

---

## Files in this folder

| File | What it is |
|---|---|
| `E-Clerk_One_Page_Explainer.pdf` and `.docx` | The one-page version that was sent as PDF and Word. To fit one page, a few lines were cut (listed in `planning/discussion/11-deliverables-and-later-rounds.md`) |
| `one-page-explainer-preview.jpg` | A picture of that page |
| `online-doc-export.pdf` | The live doc exported as PDF (three pages) |
| `build.js` | The script that makes the Word file (`node build.js`, needs the `docx` package) |

One open question was left as a comment on the live doc: should FX stay limited to confirmations, or get full support?
