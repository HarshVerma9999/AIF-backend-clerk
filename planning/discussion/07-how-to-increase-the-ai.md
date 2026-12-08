# 7. How can we increase the AI in the project?

**Harsh asked:** how can we increase the AI application in our project? do you have any ideas for it?

**Claude answered:**

Yes, there's plenty of room to add AI. The honest catch is that adding *more* features makes the project thinner, not stronger. The best way to increase the AI is to make each part **smarter and measurable**, and to add only a few new pieces. Below are my ideas, ranked, then what I'd actually do.

## Top ideas (recommended)

**1. Turn the Assistant into a real AI agent: the "Investigator"**
- **Today's plan:** the LLM only writes a note and an email.
- **Upgrade:** the LLM investigates a break the way a clerk would, using tools it can call:
  - look up the firm's trade record
  - check the agreed broker fee schedule
  - check the settlement details on file
  - check market holidays
  - run exact calculations through code, never in its own head

  It then concludes something like: "quantity typo on our side; the trader's ticket says 1,000".
- **AI technique:** a tool-using LLM agent (ReAct style), running free on a laptop with Ollama and a 7–8B model such as Qwen 2.5 or Llama 3.1.
- **How we prove it:** on 100 planted breaks, how often does it find the correct root cause?
- **Why it earns marks:** this is exactly the course's back-office LLM-agent topic, and the strongest "wow" moment for a demo.

**2. Give the agent a rulebook (RAG)**
RAG means the AI looks up documents before answering. Here the agent searches fee schedules, settlement rules, CSDR penalty rules and the firm's procedures, and **cites the page it used**.
- **AI technique:** retrieval-augmented generation, with free local search models and a free vector store.
- **Why it earns marks:** it's how banks actually want AI deployed, with every answer traceable to a source.

**3. Upgrade "never confidently wrong" to a statistical guarantee**
- **Upgrade:** use **conformal prediction**, a method that turns "we try to keep false matches low" into a stated guarantee: "of the trades marked *matched*, the error rate stays under 1%". The guarantee assumes new trades resemble the test data, and we state that.
- **Why it earns marks:** it's genuinely innovative for this area, cheap to build, and a very strong line for the Dean and for bank pitches.

**4. Let the system learn from people efficiently (active learning)**
- **Upgrade:** instead of retraining on random corrections, the model picks the cases it's *most unsure about* and asks humans to label those first.
- **How we prove it:** a chart of accuracy against the number of human labels, compared with picking cases at random.
- **Why it earns marks:** it shows the AI gets better with use while needing less human effort, a strong business point.

## Good additions (only if time allows)

| Idea | What it does in plain English | AI technique | Effort |
|---|---|---|---|
| **Root-cause clustering** | Groups breaks into patterns, e.g. "Broker X's new PDF layout misreads fees, 38 breaks this week". Spots the *cause*, not just the case | Text embeddings + clustering | Low |
| **Ask in plain English** | A user types "show me EUR breaks over €1m with Broker X" and gets the answer | LLM text-to-SQL | Low–medium |
| **Layout-aware Reader** | Reads the PDF's layout and position of text, not just the words. Compared against a text-only model | Document AI models such as LiLT or Donut | Medium |
| **Drift alarm** | Warns when a broker changes its document format and accuracy starts dropping | Model monitoring | Low |
| **Deep-learning anomaly detection** | Learns what "normal" trades look like and flags unusual ones | Autoencoder vs Isolation Forest | Medium |

## What I would *not* add
- **Graph neural networks or fancy forecasting models:** impressive names, but weak data to back them up, and they eat weeks.
- **An LLM that approves or books anything:** it breaks our trust story.

## My recommendation
**Add ideas 1, 2 and 3. Do 4 if time allows.**
- **Cost in time:** about one extra milestone of work, mostly in the Assistant area.
- **To pay for it:** drop the Fee checker to "could" level. It's the least AI-heavy add-on.
- **Cost in money:** still $0, all of it free and local.

**What you get:** the project then shows **five AI families**: document AI, machine learning, an LLM agent with RAG, statistical guarantees, and learning from human feedback. That's a far stronger answer to "where is the AI?"

Tell me which ideas you want in, and I'll update the deck, the one-pager and the Matcher/Assistant plan to match.
