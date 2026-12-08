# 3. The first full plan ("how I'd make this a top-mark project")

> Status: this is the **first** plan. Parts of it were later corrected by the self-audit (file 04) and replaced by the product blueprint (`planning/blueprint/`). Where they disagree, the blueprint wins. The biggest changes: no paid API (local or free models only), the stations were regrouped into seven functions, and the name "E-Clerk" became the working name "Counterfoil".

**Harsh asked:** as someone who has utmost knowledge in this field. i want you to give me detailed ot the core explanations with reasoning of how will you create this project and convert it into 100/100 project. it does not mean that we have to built on top on that repo exactly but we can start from scratch as well.

explain it in very easy simple english as if i am an ameteur and you are explaining me what needs to be done and what is going to be built.

if you want to discuss on even the slightest of the topic, do it with me even to the tiniest details if required but once we are done with it. i want to us to create something which is impeccable.

**Claude answered:**

# How I'd build the "Back-Office E-Clerk" as a top-mark project

I'd start from scratch, but keep the best ideas from FilingLens. Below is the full plan in plain English: first what we build, then why each part exists, how we prove it works, and how it earns marks. At the end there's a list of decisions I want to go through with you one by one.

---

## 0. First, an honest word about "100/100"

Nobody can promise a mark. What we *can* do is design the project so that every line of the marking rubric has hard proof behind it.

The course outline in the repo grades the prototype (35% of the unit) on four things:
- **Design Excellence:** complete design backed by thorough research
- **Innovation:** a genuinely new approach
- **Application of Techniques:** "masterful" use of deep learning
- **Demonstration:** it works flawlessly

On top of that you have four written submissions (proposal, interim report, final report, slides) and the graded critique of another group. Every part of this plan is tied to one of those. If a feature doesn't earn marks or make the product more believable, we don't build it.

---

## 1. The story: what are we building?

**Imagine one day in a trading firm's back office.**

Yesterday the firm's traders made 4,000 trades. This morning:
- Brokers send **confirmations**: PDFs and emails saying "you bought 10,000 Reliance shares at ₹2,950 from us." Every broker uses a different layout.
- The **custodian** (the bank that holds the firm's shares and cash) sends a **statement** of what actually moved.
- The firm has its own record of what the traders *think* they did, called the **trade blotter**.

A human clerk has to check that all three agree. About 95% match easily. The other 5% are **breaks**: something doesn't match. Typical causes:
- the price is different
- the quantity is off by a zero
- a broker charged the wrong commission
- a trade is missing or booked twice
- the bank account details are wrong

The clerk investigates each break, emails the broker, fixes it, and hopes it gets fixed before the **settlement deadline** (when cash and shares actually change hands). If it misses the deadline, the trade **fails**, and fails cost money in penalties, funding costs and reputation.

**Why this matters right now:** the deadline is shrinking.
- Europe and the UK are moving to a mandatory T+1 settlement regime, with trades settled one day after the transaction date, from 11 October 2027.
- In the EU, an average of EUR 70.43 million cash penalties is incurred monthly for late matching and settlement fails.
- Less time to fix things means manual clerks can't keep up.

**What we build:** an **AI clerk** that does the boring 95% by itself. It hands the human only the hard 5%, already investigated, explained, and with a fix drafted. It is *never allowed to pretend it's sure when it isn't*.

**One-line pitch:**
> "E-Clerk reads every confirmation, matches every trade, explains every break and warns you which trades will fail, before they fail. And it never hides a problem by guessing."

("E-Clerk" is a working name; we can choose a better one together.)

---

## 2. What exactly gets built: an assembly line with 7 stations

Think of it as a factory line. A document comes in at one end; at the other end a human presses "Approve".

### Station 0: the Trade World Simulator (our data factory)

**What it is:** a program that creates a realistic *fake* trading firm. It produces:
- traders and trades
- brokers, each with their own confirmation layout
- custodian statements and bank details
- mistakes, injected on purpose

**Why we need it:** no bank will give students real trade data, because it's confidential. Every serious team in this space faces the same problem. Our answer is the same one pilots use: train in a flight simulator. And a simulator has one huge advantage: **we know the right answer for every case**, because we planted every mistake. That is what lets us *measure* accuracy honestly.

**How we make it realistic, not toy-like:**
- **Real details:** real stock identifiers (ticker and ISIN, the international ID code for a security), real market holiday calendars, realistic price ranges, real settlement rules (T+1 vs T+2).
- **Real mistake types**, at frequencies we justify from industry sources.
- **Real-looking documents:** 8–10 different confirmation layouts, some clean PDFs, some "scanned" with noise, some as email text. We design them ourselves and never copy a real broker's logo.
- **A "never-seen layouts" test set.** This is the most important anti-cheating rule. If we train and test on the same layouts, the score is fake. We hold back 2–3 layouts the model never sees in training, and test on those. A critic group will look for exactly this mistake; we'll have already closed it.
- **A realism check by a real person.** We show the simulator's output to someone who has worked in a broker or bank back office, and record their feedback.

### Station 1: the Reader (document understanding, deep learning #1)

**What it does:** reads a confirmation PDF or email and pulls out the fields in a fixed format: trade date, settlement date, security, buy or sell, quantity, price, currency, commission, counterparty, account details.

**Simple example:** a messy PDF goes in, and a clean row comes out: `BUY | INE002A01018 | 10,000 | 2,950.00 INR | comm 1,475.00`.

**How the AI works:** we **fine-tune a small transformer model** (the same family of technology as ChatGPT, but small and trained only for this job) to label each word: "this word is the price", "this is the quantity". We compare it against two baselines:
1. simple hand-written rules
2. a big LLM simply asked to extract the fields

**How we prove it:** we report accuracy per field, *on the never-seen layouts*. If our small trained model beats rules and is close to or better than the big LLM, while being cheaper, faster and private, that's a strong result.

**Why it earns marks:** it's real deep learning, trained by us and fairly compared, which is exactly what the rubric's "Application of Techniques" row asks for.

### Station 2: the Matcher (core of the product, deep learning #2)

**What it does:** pairs each confirmation with the right trade in the firm's own records.

**Why it's not trivial:** IDs differ between systems, prices get rounded, one big order gets split into three confirmations, dates shift, names are spelled differently ("HDFC Sec" vs "HDFC Securities Ltd").

**How it works, in two steps:**
1. **Exact rules first.** Obvious matches get matched by plain code. This is fast, cheap and 100% explainable.
2. **A learned matcher for the leftovers.** A model looks at a pair and scores "how likely is it that these two are the same trade?"

**The golden rule (our main innovation):** a *wrong* auto-match is the worst possible error. It **hides** a real problem, and nobody will look at it again. So the Matcher has three answers, not two:
- "Matched": only when very confident
- "Not matched"
- **"Not sure, a human must look"**

We measure the **false-match rate**: how often it says "matched" when it was wrong. We tune the system so that rate is close to zero, even if that means sending a few more cases to humans.

This is the best idea from FilingLens ("never be confidently wrong"), moved to a place where it matters far more in money.

### Station 3: the Detective (break diagnosis, deep learning #3)

**What it does:** for every break, it says *what kind* of problem it is and *why*.
- Type: price, quantity, wrong side, date, fees, account details, missing trade, duplicate, or timing.
- Explanation, for example: "Broker confirmed 1,000 shares; our system booked 10,000. Probable typing error on our side, because the trader's order ticket says 1,000."

**How the AI works:**
- A classifier model predicts the break type.
- Plain code then gathers the evidence: the two records side by side, with the differing fields highlighted.

**How we prove it:** we compare it with simple rules, using accuracy per break type. We also publish a **confusion table** showing which types it mixes up, so we're honest about its weak spots.

### Station 4: the Fortune Teller (settlement-fail prediction, deep learning #4)

**What it does:** *before* the settlement deadline, it predicts which trades are likely to fail, and how much money is at risk.

**Simple example:** "Trade #4471 has a 78% chance of failing. The counterparty has failed 6 times this month, the account details changed yesterday, and the trade was confirmed late. Value at risk of penalty: €3,200."

**How the AI works:** a model trained on the simulator's history: counterparty behaviour, timing, missing data, trade size. We compare a standard method (gradient boosting, very strong on tables of data) with a neural network, and we report honestly which one wins.

**Why it matters:** it moves the clerk from *reacting* to fails to *preventing* them. That's the line big companies care about most.

### Station 5: the Assistant (LLM agent, satisfies week 12 and outcome A)

**What it does:** for each break, an LLM agent:
- reads the evidence and the Detective's diagnosis
- writes a short note in plain English for the human
- drafts the email to the broker ("Please confirm quantity on trade ref X; our records show…")
- proposes a correcting entry

**Strict limits (and this is a feature we show off):**
- It **cannot approve** anything.
- It **cannot change numbers**. All arithmetic is done by plain code, never by the LLM.
- It **cannot send emails**. A human clicks send.
- Every step it takes is logged.

**How we prove it:** a small blind test. Clerks (our classmates acting as clerks) rate its notes and drafts for usefulness and correctness, and we count how often it was wrong.

### Station 6: the Control Room (the app people see)

A clean, professional 2D web app with these screens:
1. **Morning dashboard:** "4,000 trades, 3,812 auto-matched, 142 breaks, 9 at risk of failing, €41k exposure", with every number clickable.
2. **Break queue:** sorted by urgency and money at risk.
3. **Break detail:** the document on the left with the extracted fields highlighted, the firm's record on the right, the differences in red, the AI's diagnosis, the drafted email, and **Approve / Edit / Reject** buttons.
4. **Audit trail:** who did what and when, permanently recorded.
5. **Model lab:** how accurate each AI part is, and the data behind every chart.

### The learning loop (the "it gets smarter" feature)

Every time a human corrects the AI, that correction is saved. Periodically we retrain on those corrections and show that accuracy improves. That's a powerful demo moment and a strong pitch point: "the more your team uses it, the better it gets."

---

## 3. How we prove the whole thing is worth it: the clerk test

Model accuracy alone doesn't convince a bank. So we run a **timed experiment** with 8–12 classmates:
- **Half the cases:** they resolve breaks the old way (Excel, PDFs and email).
- **The other half:** they use E-Clerk.
- **We swap the order between people**, so learning effects don't bias the result.

We measure:
- time per break
- wrong approvals
- missed problems

If the result is something like "breaks resolved 3× faster with fewer mistakes", that becomes the headline of the final report and the pitch. We report it honestly as a small pilot, not as proof.

We then turn it into money with a simple cost model: hours saved × clerk salary, plus penalties avoided. We label it clearly as a **simulation** with stated assumptions, never as real savings.

---

## 4. How this covers the whole course, not just week 12

The prototype is marked against all four course outcomes, A to D. FilingLens dropped B, C and D. This design covers all four naturally, without bolting on unrelated modules:

| Outcome | How E-Clerk covers it |
|---|---|
| **A.** AI and LLMs in finance | The Reader (LLM baseline), the Assistant agent, and a literature review of AI in post-trade operations |
| **B.** Risk and loss analytics, stress testing | **Counterparty exposure from failed trades:** money at risk if a fail turns into a default. Plus a **stress test:** "what if volume doubles, or our biggest broker has an outage?" showing how breaks and fails grow |
| **C.** Fraud and pattern detection | An **anomaly watch:** off-market prices, duplicate payments, "fat-finger" quantities (typing mistakes like an extra zero), and unusual counterparty patterns. Kept honest and modest |
| **D.** Trading tools and investment analytics | Order types, brokers and settlement mechanics (weeks 7–9), plus a **commission and fee checker** that compares what each broker charged against the agreed fee schedule. That is a form of transaction-cost analysis |

This is a big advantage: one coherent product, and every outcome is touched.

---

## 5. What we deliberately do NOT build

Saying no is part of getting full marks.
- **No 3D globe, no fancy 3D pages.** They look nice but prove nothing, and they eat weeks.
- **No real bank connections.** We describe how it would plug into real systems (SWIFT messages, FIX, a custodian's API) as the "path to production".
- **Nothing automatic that changes money or sends messages.** A human always approves.
- **No trading or investment advice.**

---

## 6. Technology choices (decided, not left open)

| Part | Choice | Why |
|---|---|---|
| Language | Python | All four teammates can work in it |
| Backend | FastAPI | Simple, fast, and the team already has it |
| Database | SQLite for the demo, PostgreSQL in the "production" design | Zero setup for the demo, a credible story for the pitch |
| Front-end | Next.js, clean 2D design | Looks professional, which matters for "Design Excellence" |
| Models | PyTorch + Hugging Face for the transformers; LightGBM as the strong baseline | Industry standard and free |
| LLM | A hosted LLM API for quality, with saved responses so the demo works offline (later changed: free and local only, see file 04) | All our data is synthetic, so no privacy problem sending it to an API |
| Training | Free Kaggle or Colab GPUs | These models are small; laptops are enough for most of it |
| Demo | One command starts everything, with a fixed random "seed" (same scenario every time) and a backup video | "Functioning flawlessly" means it can't depend on luck |

---

## 7. Team split (a suggestion: four owners, one station group each)

| Person | Owns | Report sections |
|---|---|---|
| Data & Reader | Simulator, document layouts, extraction model | Data, simulator design, extraction results |
| Matcher & Detective | Matching model, break classifier, experiments | Method, results, ablations |
| **Agent, Trust & Risk** (fits Harsh, since it's his FilingLens role) | Never-confidently-wrong rules, the LLM agent, fail predictor and exposure, clerk test, regulation | Trust, risk (outcome B), responsible AI, user study |
| Control Room & Product | App, dashboard, audit trail, demo, slides | Prototype, business case |

Note: the real work plan for the four people is still parked. Harsh will ask for it when he is ready.

---

## 8. Milestones

1. **M1, Proposal ready:** topic locked, research done, simulator designed on paper, data contracts written, baselines planned.
2. **M2, Simulator and baselines working:** fake trading world generating documents and breaks; rules-only Reader, Matcher and Detective running, with first numbers.
3. **M3, AI models trained:** Reader, Matcher, Detective and Fortune Teller beat their baselines on the never-seen test set. *(Interim report sits between M2 and M3: real baseline numbers plus first model results.)*
4. **M4, Full loop in the app:** document in, match, diagnose, agent note, human approves, audit, dashboard. Learning loop shown once.
5. **M5, Proof:** clerk test done, stress test and exposure analysis done, results frozen. *(Final report.)*
6. **M6, Presentation:** rehearsed demo, backup video, a Q&A bank of likely questions.

---

## 9. What we keep from FilingLens

We don't throw away the good engineering habits:
- clear data contracts between stations
- "numbers only from code, never typed by hand"
- every claim labelled as real, synthetic or an assumption
- the critique playbook
- CI tests and the task board

The domain changes; the discipline stays.

---

## 10. Decisions to make together

These are the things I want to settle with you, one at a time, before we lock the design:

1. **Group alignment (most important).** This is a group project already set up around FilingLens. Is "back office e-clerk in trading" officially your group's assigned topic, or something you want to propose? Switching needs Krishna, Yash and Atharva on board, and probably a quick yes from Dr. Guha.
2. **Market and asset type.** My recommendation is **cash equities** (shares) first, because it's the cleanest, best-documented case and the most relevant for big banks. **FX** (currency trades) can be a stretch goal. There's also a third option: a **retail forex/CFD broker's back office** (MT5 trades vs liquidity-provider statements). It's closer to the world you already know, but a weaker story for big-bank pitches and for the course outcomes. Which way are you leaning?
3. **Which market's rules?** EU/UK (the T+1 deadline in October 2027 makes a strong story), US (already on T+1), or India/UAE (local relevance for a Dubai presentation)?
4. **A real back-office person.** Do you know anyone who works or has worked in operations at a broker, bank or fund? Even one 30-minute interview hugely strengthens "Design Excellence" and our claims about realism.
5. **Deadlines and rules.** Do we know the real submission dates, and whether the prototype must cover all of outcomes A–D?
6. **LLM budget.** Are we allowed to use a paid API (likely a few dollars total), or must everything be free and open-source?

Let's start with **#1 and #2**. Tell me where things stand with your group, and which market you're drawn to. Then we'll go into each station in as much detail as you want.

---

**Harsh's answers to these six questions** (his next message, verbatim):

1. it is the officially assigned topic so no approvals required
2. i think we should go for cash equities and FX. rather than going for forex/CFDs as you have stated it correctly that it is not really for bank pitches. however if we go for the CFDs then we will open a HUGE market potential for us.
3. go with EU/UK for now so that we are able tp show it with concrete evidence
4. yes i do know such a person who has slightly told me about stuff as well, i think we should build it and then show it to them.
5. i need a full proof plan and a slide deck explaining exactly what we are going to build tonight. once i get it approved by Dr.Guha tomorrow, my team will start building it and that is when we will distribute the work.
6. **no paid API for the prototype, it has to be free. if the idea is really liked and is suggested to be converted to a real life model to be sold that is when we will invest money. also if it is going to be paid, tell me the costing as well.**
