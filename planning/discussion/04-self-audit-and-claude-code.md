# 4. Self-audit of the plan, and "can we build it with Claude Code?"

**Harsh asked** (after giving his six answers, see the end of file 03):

before you start running off with these pointers ahead, i want you to first give me confidence score on the entire pipeline planning you have given above. i want you to audit your own work word by word and see whether there is any scope of improving or not. also i need you to tell me can my team build this entire project using claude code??

**Claude answered:**

Here's the honest audit you asked for, before I build anything.

## Overall confidence in my plan: 68 / 100 as written

The core idea is strong. But reading it back line by line, I found real weaknesses: one serious, several medium, a few small. After the fixes below I'd put it at about **88/100**. The last 12 points can't be fixed by planning, only by execution, an expert's feedback, and Dr. Guha's answers.

| Part of the plan | Score | Main problem |
|---|---|---|
| Problem and story | 85 | Some numbers were invented for illustration but not labelled as such |
| Accuracy of finance detail | 70 | FX and equities treated as the same thing; no real message standards |
| How we prove results | **55** | The fake-data trap (below), the biggest flaw |
| Deep-learning fit to the rubric | 75 | Too many models, and some may lose to simpler methods |
| Coverage of course outcomes A–D | **55** | I oversold this |
| Can the team build it in time | 60 | Too much scope; the free-only rule breaks one part |
| Demo reliability | 80 | Fine, with small fixes |
| Pitch to big companies | 70 | I never compared us to existing competitors |

---

## What's wrong, from most to least serious

### 1. The fake-data trap (serious)

I said the simulator is great because "we know the right answer". That's true, but there's a trap. If **we** write the rule that creates the mistakes, an AI model can simply learn **our rule** back. Then it scores 99% and we look brilliant, but we've proven nothing.

The Fortune Teller is the worst case. If our code says "trades with counterparty X fail 30% of the time", the model just rediscovers the 30% we typed in. A sharp critic or Dr. Guha will say: *"You predicted your own random numbers."*

My "never-seen layouts" fix only protected the Reader. The Matcher, Detective and Fortune Teller had no protection.

**Fix:**
- **Hidden causes and noise.** Fails depend on hidden factors the model can't see directly, plus randomness, plus some wrong labels, the way real life is messy.
- **Tests under changed conditions.** Every model is also tested on new counterparties, a different mix of mistakes, and a "stress day". This shows it learned patterns, not our formula.
- **Tie the settings to published numbers.** Break and fail rates are set from published European statistics where possible, and every setting is listed in a table with its source or marked as an assumption.
- **Claim less, honestly.** The Fortune Teller is framed as "the pipeline works and is ready for real data", not "we can predict real fails". That honesty earns marks instead of losing them.

### 2. I oversold coverage of course outcomes A–D (serious)

I said E-Clerk covers all four "naturally". In reality:
- **A (AI and LLMs in finance):** genuinely covered.
- **B (credit risk):** in the course this means credit scoring, PD/LGD/EAD and Basel. "Money at risk from failed trades" is related but not the same thing.
- **C (fraud, fraud rings):** "fat-finger" and off-market price checks are closer to operational risk than fraud.
- **D (trading):** a fee checker is not really transaction-cost analysis, which is about execution quality.

So it's genuine for A, partial for B and D, and thin for C.

**Fix:** state it honestly as "strong on A and back-office automation, with real touches on B, C and D". Then ask Dr. Guha tomorrow: *"Since each group picks one area, is that acceptable?"* The repo itself says he told groups to pick one area, so he will likely agree. Better that he hears it from us than finds it himself.

### 3. The free-only rule breaks part of my plan (serious, caused by your new constraint)

I had planned a paid hosted LLM for the Assistant. That's now off. It has to be a small open model running on your own laptops through Ollama, a free tool that runs AI models locally.

Consequences:
- **Lower writing quality.** We need template fallbacks.
- **It must run on the presenting MacBook.** RAM matters; I'll specify the model size.
- **Tool use is unproven.** Whether small models reliably follow tool instructions has to be tested in the first milestone.

**The upside, and it's a big one:** this becomes a selling point. *"Runs fully on the bank's own machines; no client data ever goes to an outside AI company."* Banks care about that a lot.

### 4. Too many models for the time available (medium)

I listed four trained models plus an agent. At about 4 hours per person per week, that's too much to do *well*. Doing four models badly scores worse than doing two excellently.

**Fix:** a clear priority order.

| Priority | What's in it |
|---|---|
| **Must** | Reader (the main deep-learning showcase) and Matcher (the innovation) |
| **Should** | Detective, built cheaply as a second output of the Matcher model, so it isn't a separate project |
| **Could** | Fortune Teller (simple model vs a small neural net) and the learning loop |

If time runs short, we cut from the bottom, and the project still stands.

### 5. Equities and FX are different worlds (medium)

I treated them as the same pipeline. They aren't:

| | Cash equities | FX |
|---|---|---|
| Identifier | ISIN | Currency pair, no ISIN |
| Where it settles | A securities depository (for example T2S in Europe) | Often through CLS, a payment-versus-payment system |
| Confirmation messages | SWIFT MT515/MT518 | SWIFT MT300 |
| Main risk | CSDR fail penalties | Settlement risk: one side pays and the other doesn't (Herstatt risk); no CSDR penalties |

**My decision:** equities is the full pipeline. FX is "light": confirmations, matching and breaks only, with no fail prediction. That still shows the system works across asset classes without doubling the work.

### 6. Invented numbers that weren't labelled (medium)

"4,000 trades", "95% match", "3× faster" and "€3,200" were examples, but I wrote them as if they were facts. A critic would pounce.

**Fix:** every number in the plan and deck is either sourced or clearly marked *illustrative*.

### 7. A missing step: scanned documents need OCR (medium)

OCR (optical character recognition) turns a picture of text into actual text. I mentioned "scanned" PDFs but forgot this extra stage, which adds its own errors.

**Fix:** a mild scan effect only, with free Tesseract OCR as an explicit step, and results reported separately for clean and scanned documents.

### 8. No competitor comparison (medium)

Big firms already sell in this space: Duco, SmartStream, Gresham, Broadridge, OSTTRA. Duco even launched "agentic" post-trade AI in May 2026. Without positioning against them, our "Innovation" claim is weak.

**Fix:** a competitor slide, and an innovation claim we can actually defend:
1. a measurable "never confidently wrong" guarantee
2. fails predicted *before* they happen, not just matched afterwards
3. a break explanation with evidence for every case
4. small, private models that run on the bank's own machines

### 9. Smaller fixes

- **Regulation slide:** add DORA, the EU's operational-resilience rules for financial firms. They matter for any bank buying an AI operations tool.
- **Clerk test:** classmates are not real clerks. Label it a pilot and use a consent form.
- **Message standards:** the realism section needed the industry formats (SWIFT messages, ISO 20022), which I didn't mention.
- **Unconfirmed weights:** I said the prototype is "35%" and named "four written submissions". The 35% is from the official outline; the four submissions come from the instructor's spoken brief noted in the repo. We should confirm both tomorrow.

---

## On your decisions

1. **Officially assigned topic:** good, that removes the biggest risk.
2. **Equities + FX, and CFDs:** agreed on equities plus light FX, as above. CFDs are worth a word. You're right that the market is large. But CFDs are cash-settled contracts with no central depository, so the "settlement fail" story doesn't apply. Their back-office pain is different: matching trading-platform (MT5) trades with the liquidity provider, client deposits and withdrawals, and partner/IB rebates. **My recommendation:** build the engine so each asset class is a plug-in, then show CFD brokers as the **"phase 2 market"** on the business slide. That gives you the big-market story without the build cost.
3. **EU/UK:** agreed. The 11 October 2027 T+1 date is a strong, concrete hook.
4. **Your back-office contact:** I'd **disagree slightly** with showing them only after we build. Everything rests on the simulator being realistic. If we get the break types or flows wrong, every result built on top is wrong. Ask them for **20 minutes now** to check one list: the break types and how often each happens. Then show them the finished product later. Two touches, not one.
5. **Plan and deck tonight:** yes, see the next steps below.
6. **Free only:** agreed, with local models. I'll include a **costing section for the paid version** (cloud model, hosting, per-trade cost). I'll look up current prices rather than guess, because pricing changes often.

---

## Can your team build all of this with Claude Code?

**Yes, about 85–90% of the coding, with a few real caveats.**

**What Claude Code handles well:**
- the simulator and document generator
- the FastAPI backend and the web app
- training and evaluation scripts
- tests and the CI setup
- the Ollama agent wiring and data-format checks

This kind of well-specified Python and web code is exactly its strength.

**What it can't do for you:**
1. **Supply GPUs.** It writes the training notebooks; someone runs them on free Kaggle or Colab, or on a Mac for the small models.
2. **Guarantee the finance is right.** It can write a convincing but wrong settlement rule. A human must check domain logic against the plan; that's why every plan item gets a written "how we check it".
3. **Keep four people's code consistent on its own.** Four people with four AI assistants drift apart unless there are fixed data formats (contracts), one shared repo, and automatic tests. I'll write those into the plan from day one.
4. **Answer the viva questions for you.** Each person must understand their own part. The plan will include a "what you must be able to explain" list per person.
5. **Settle the AI-use rules.** Check S P Jain's rules on AI-assisted code, and declare Claude Code use in the report. Declaring it is safer than hiding it.
6. **Make Claude Code itself free.** It needs a paid Claude plan. Your "free" rule is about the *prototype*, so this is a team decision on development tools, but you should know it.

---

## Next step

If you're happy with these corrections, say **"go"**. I'll then build, tonight:
1. **The full plan:** all the fixes above built in; every station explained (what it does, how we check it, must/should/could priority); the simulator design with a source for each setting; milestones; the team split; risks; the paid-version costing; and the questions for Dr. Guha.
2. **The approval deck:** about 12–15 slides, in plain English, built to get a "yes" tomorrow.

One quick question first: how long is your slot with Dr. Guha (5 minutes? 15?), and will you present on screen or just send it? That decides how many slides and how dense they should be.
