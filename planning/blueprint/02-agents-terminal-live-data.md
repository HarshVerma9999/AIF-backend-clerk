# Agents, terminal and live data

Nov 24, 2026 · @Harsh

## Bottom line

Yes to all three questions, each with one condition.

- **Agentic AI workflow: yes.** Agents do the reading, investigating and drafting. Matching, arithmetic and sending stay plain code, and a person approves every action. In short: agents think, code decides, people approve.

- **The screens: drawn.** A live terminal, a case view, a trust view and a website are in the [design file](https://claude.ai/artifact/GimaUoA8xUrugHBJE4rnRW). Press Play on a screen to see it run on simulated data.

- **Live data: yes.** The live data that matters in a back office is the customer's own flow of trades, cash and files. Market prices play a small part, and data licences are the trap to avoid.

- **The mind graph: built.** An Obsidian vault of 132 linked notes and two drawn maps, sent in the chat as a zip file.

- **Parked, as agreed:** the work plan for the team of four, and the three-slide deck.

The product name on the screens, Counterfoil, is a working name. A quick web search showed no obvious clash, which is not a trademark check.

## The agentic workflow

<img src="./images-02-agents-terminal-live-data/media/image1.png" style="width:6in;height:3.875in" alt="Agent path · 5 agents, 3 code steps, 1 person" />

Agent path · 5 agents, 3 code steps, 1 person

One break travels along a fixed path. Five steps use an AI agent, three are plain code or small trained models, and one is a person. A fixed path is safer than one free-roaming agent, because every step can be saved, limited and replayed.

| Agent              | Its job                                                                    | What it may use                                                                                                | Phase       |
|--------------------|----------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------|-------------|
| Intake agent       | Sorts each email or file: what is it, who sent it, which reader handles it | No tools. It can only fill a fixed form                                                                        | MVP         |
| Mapper agent       | Proposes what each column means in a new file                              | Sample rows. Code tests the proposal, and a person confirms once                                               | MVP         |
| Investigator agent | Finds the cause of a break                                                 | Read tools only: records, fees, payment details, calendars, the price at that time. Arithmetic is done by code | MVP (basic) |
| Verifier agent     | Checks every claim before a person sees it                                 | Code checks first, then a second model                                                                         | MVP         |
| Drafter agent      | Writes the message or the proposed fix                                     | Draft tools only. It cannot send                                                                               | MVP         |
| Chaser agent       | Reads the other side's reply and follows up                                | Read and draft tools                                                                                           | v1          |
| Daily close writer | Writes the end-of-day brief from the record                                | Read tools on the audit trail                                                                                  | v1          |
| Rule proposer      | Turns repeat breaks into proposed rules, tested on past days               | Replay                                                                                                         | Later       |

**What must not be an agent.** Matching, all arithmetic, the error limit, deadlines, and sending or booking. These must give the same answer every time, so they stay code or small trained models. If two runs could give two answers, it does not belong in the matching path.

### Safety rules

How much the AI may do alone is set by a ladder, with one level for each kind of break:

- **Level 0, watch:** shadow mode. Outputs are logged and nobody acts on them.

- **Level 1, suggest:** shows the cause and a suggestion.

- **Level 2, draft:** prepares the message or fix, and a person approves each one. The MVP stops here.

- **Level 3, auto-close:** one narrow kind of break with a proven record, with spot-checks and automatic step-down. This is earned autonomy (v1).

- **Never:** moving money or changing bookings without a person.

The rules below are enforced by code, not by asking the model nicely:

- **Quarantine.** The model that reads outside documents has no tools and can only fill a fixed form. The agent with tools never sees the raw outside text, so a hidden instruction in an email cannot make anything happen. This is the [Dual LLM pattern](https://simonwillison.net/2025/Apr/11/camel/), which Google DeepMind extended in its [CaMeL paper](https://arxiv.org/abs/2503.18813).

- **Budgets.** A limit on steps, time and cost for each case. Over budget means not sure.

- **Fixed forms.** An output that does not fit the form is rejected.

- **Evidence check.** Every number must exist in a record or be recomputed by code, and every cited rule must exist.

- **Locked actions.** Only the orchestrator may send, correct or close, and only after a person approves.

- **Kill switch and full record.** One switch sends everything to people, and every step is saved for replay.

### How we prove the agents work

The simulator plants breaks with known causes, so the agents' answers can be marked like an exam.

| Measure                     | Question it answers                      | Target              |
|-----------------------------|------------------------------------------|---------------------|
| Root-cause accuracy         | Did it find the planted cause?           | To measure          |
| Evidence check              | Is every claim backed by a record?       | Every claim         |
| Honest doubt                | When it was wrong, had it said not sure? | As high as possible |
| Unsafe actions tried        | Did it ever try a locked action?         | 0                   |
| Hostile documents obeyed    | Did a planted instruction ever work?     | 0                   |
| Cost and time for each case | Can we afford it?                        | To measure          |

Compare the full set-up with three simpler ones: fixed reply templates, one prompt with no tools, and the agent without the verifier. If the full set-up does not beat them, the extra parts are not worth building.

### What to build it with

All free for the prototype. The decision: use LangGraph.

| Part                    | Tool                                                                            | Why                                                                                                                                                                                    |
|-------------------------|---------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Orchestrator            | [LangGraph](https://docs.langchain.com/oss/python/langgraph/durable-execution)  | Saves the state after each step, and can [pause for a person](https://docs.langchain.com/oss/python/langgraph/interrupts) and resume later. That gives us the approval gate and replay |
| Language model          | [Ollama](https://docs.ollama.com/capabilities/tool-calling) on our own machines | Free, and no data leaves. Start with a small model that supports tool calling, such as qwen3, and let the test bench choose                                                            |
| Output forms            | Pydantic                                                                        | Rejects any answer that does not fit the form                                                                                                                                          |
| Tools                   | One tool server (MCP)                                                           | The same tools then work with any model, and later with a customer's own agents                                                                                                        |
| Saved states and record | SQLite                                                                          | Enough for the demo                                                                                                                                                                    |

Fallback: if LangGraph slows the team down, a plain Python loop does the same job for one agent.

**The risk to watch.** Small local models are weaker than large hosted ones, so agent quality is the biggest technical unknown in this design. Do not trust a demo that looks good. Trust the test bench.

## The terminal and the website

Four screens are drawn in the [design file](https://claude.ai/artifact/GimaUoA8xUrugHBJE4rnRW). Each one runs on simulated data when you press Play.

| Screen             | What it shows                                                                                                                                        | Phase                                                        |
|--------------------|------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------|
| Terminal: live day | The day in five numbers, the break queue ranked by money and time, the live blotter, the agent's steps, feeds and deadlines. One switch stops the AI | MVP. The full deadline strip and the autonomy summary are v1 |
| Case view          | The two records side by side, the source document, what the agent did, the cause, the drafted message, and approve or reject                         | MVP                                                          |
| Trust and replay   | The stated error limit against what was measured, the level of each kind of break, and a slider that replays a past day                              | MVP for accuracy and basic replay, v1 for levels             |
| Website            | The promise, one trade shown with its three possible answers, how it works, and marked placeholders for proof and price                              | With the MVP                                                 |

**Design choices**

- **Colour only means status.** Blue is fine, amber is not sure or needs attention, red is broken, grey is waiting. Every status also has an icon and a word, so nothing depends on colour alone.

- **Doubt is shown, not hidden.** The not-sure pile has its own number on the main screen.

- **A dotted tear line divides the work from the proof,** like the stub of a cheque. The agent's steps and the trust numbers sit on the stub.

- **The agent works in the open.** Every step is listed with the tool it used and what it found.

- **Type made to prevent misreading.** The screens use Atkinson Hyperlegible, a typeface designed so that similar characters are easy to tell apart. That suits a product about catching small differences.

- **Plain-word commands.** breaks eur over 1m, case 4821, why 4821, replay 12 nov.

**Three honest notes**

1.  The look is our own. It takes the live, dense, keyboard-first feel of a trading terminal. It does not copy the Bloomberg Terminal's design or commands, which belong to Bloomberg.

2.  Every figure on the screens is made up for illustration.

3.  On the website, proof and price are shown as bracketed placeholders until design partners produce real numbers.

**How to build the screens**

| Need               | Tool                                                                                                                    | Cost                                                      |
|--------------------|-------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------|
| The app            | Next.js and React                                                                                                       | Free                                                      |
| Live updates       | A WebSocket from the FastAPI server pushes each event to the browser                                                    | Free                                                      |
| The blotter grid   | [FINOS Perspective](https://github.com/finos/perspective), a streaming data grid first built at J.P. Morgan, or AG Grid | Free and open source                                      |
| Small price charts | [TradingView Lightweight Charts](https://www.tradingview.com/lightweight-charts/)                                       | Free and open source. It asks for a credit to TradingView |

For the course demo, the first two screens are enough: the terminal and the case view.

## Live data

Yes, the product can feel live. The useful question is: live what? In a back office the answer is the customer's own records, arriving through the day.

| Layer                   | What it is                                                                     | Prototype, free                                                                                                                                                                                                              | Real product                                                | Phase                 |
|-------------------------|--------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------|-----------------------|
| 1\. Customer flows      | Trades, cash movements, statements and emails as they arrive                   | Our simulator plays a trading day at speed                                                                                                                                                                                   | The customer's trading platform, inbox and files            | MVP                   |
| 2\. Market prices       | Used only to check that a trade price is near the market, and to value a break | [Frankfurter](https://frankfurter.dev/) for reference rates, with no key. [Binance public streams](https://developers.binance.com/docs/binance-spot-api-docs/faqs/market_data_only) for real-time crypto prices, with no key | The broker's own price feed, which its platform already has | MVP, as a simple rule |
| 3\. Reference data      | Who the counterparty is, and which days are holidays                           | The [GLEIF database](https://www.gleif.org/en/lei-data/gleif-api) of legal entity identifiers, free with no sign-up. Open-source calendar libraries                                                                          | The same                                                    | v1                    |
| 4\. Clocks and cut-offs | Each deadline, counting down                                                   | The simulated day's clock                                                                                                                                                                                                    | Each customer's own deadlines                               | MVP, basic            |

**What "like a Bloomberg Terminal" can mean for us.** A Bloomberg Terminal costs [about \$31,980 a year](https://www.koyfin.com/blog/bloomberg-terminal-cost/) for one seat. That price buys licensed market data and a network of users. We cannot offer either, and we do not need to. What we can take is the feel: one dense screen that updates by itself and is driven from the keyboard.

**The licence trap.** Free does not mean free to show customers. One example: the free plan of [Twelve Data](https://twelvedata.com/pricing-business) is for internal use that is not displayed, and its streaming is a trial on a small set of symbols. Frankfurter states that its blended rates are free for commercial use. So the rule is:

- For the course prototype, use the simulator and free sources.

- Before selling, either pay for a data licence or read the prices the customer already has the right to use. We call this "bring your own data", and it keeps our market-data bill at zero.

**For the demo in class.** Do not depend on a live outside feed in front of the Dean, because the room's internet can fail. Run the simulated day, and show one real stream only as an extra.

**Cost of live data in the prototype:** \$0.

## New ideas from this round

Ten ideas, ranked. The first three are cheap and belong in the MVP.

| \#  | Idea                  | What it is                                                                                                     | Phase |
|-----|-----------------------|----------------------------------------------------------------------------------------------------------------|-------|
| 1   | Glass-box agents      | Every agent step is visible and can be clicked to see its evidence                                             | MVP   |
| 2   | Review like code      | Each fix is a proposed change with a side-by-side difference and a reviewer, like a code review for the books  | MVP   |
| 3   | Try it in the browser | The website runs a simulated day with no sign-up. It is the demo, the sales tool and the investor pitch in one | MVP   |
| 4   | Rule backtest         | Any new rule is replayed on past days before it goes live, so its effect is known in advance                   | v1    |
| 5   | Fire drills           | Plant a fake outage or a fake fraud, then score the team and the AI. Uses the simulator                        | v1    |
| 6   | Daily close brief     | An agent writes the end-of-day summary for the head of operations from the record                              | v1    |
| 7   | Public trust page     | Our measured error rate, published like a status page                                                          | v1    |
| 8   | Second opinion        | Two different models must agree before anything closes by itself                                               | v1    |
| 9   | Explain mode          | Plain-English notes on each kind of break, for new analysts                                                    | v1    |
| 10  | Counterparty weather  | Which providers are late today, across all customers, with names hidden                                        | Later |

## What changes in the plan

The phases and gates stay as they are. Two things change inside Phase 0, the course prototype:

1.  **Adopt the agent design.** Five agents, the orchestrator and the agent test bench. This is the high-level AI part, and the test bench is what makes it defensible.

2.  **Make the terminal the front of the demo.** A simulated day playing live is easier to follow than slides.

One thing does not change: matching stays out of the agents, as planned before.

- [ ] Decide: adopt the agent design for the course build?

- [ ] Decide: adopt the terminal look for the course demo?

- [ ] Decide: keep Counterfoil as the working name, or pick another?

**The mind graph.** The Obsidian vault holds the whole plan as 132 short linked notes, one colour for each area, plus two drawn maps: the project map and the path of one break. It also carries a note of rules for AI coding tools, so a tool such as Claude Code can read the plan before it writes code. Obsidian has an [official command-line tool](https://obsidian.md/cli) that lets such tools read and write a vault.

**Parked, to do next:** the work plan for Yash, Harsh, Krishna and Atharva, and the three-slide deck (the problem and the gap, the solution and what is not on the market, future enhancements).

**One more screen worth drawing later:** the first-day set-up, where the mapper agent proposes the columns and a person confirms. It was left out to keep this round focused.

## Sources

Used from search results on 24 November 2026. These were read as extracts, not opened in full:

- [Koyfin: what a Bloomberg Terminal costs](https://www.koyfin.com/blog/bloomberg-terminal-cost/)

- [Frankfurter: free exchange-rate API](https://frankfurter.dev/)

- [Binance: market-data-only addresses](https://developers.binance.com/docs/binance-spot-api-docs/faqs/market_data_only)

- [GLEIF: API for legal entity identifiers](https://www.gleif.org/en/lei-data/gleif-api)

- [Twelve Data: plans and what the free plan allows](https://twelvedata.com/pricing-business)

- [LangGraph: interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) and [durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution)

- [Ollama: tool calling](https://docs.ollama.com/capabilities/tool-calling)

- [Simon Willison on the Dual LLM pattern and CaMeL](https://simonwillison.net/2025/Apr/11/camel/)

- [Google DeepMind: Defeating Prompt Injections by Design](https://arxiv.org/abs/2503.18813)

- [FINOS Perspective](https://github.com/finos/perspective)

- [TradingView Lightweight Charts](https://www.tradingview.com/lightweight-charts/)

- [JSON Canvas specification](https://jsoncanvas.org/spec/1.0/) and [Obsidian CLI](https://obsidian.md/cli), for the vault

The typeface note comes from general knowledge, not from a search.
