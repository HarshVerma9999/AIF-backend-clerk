# 5. Does the project show AI in finance? Is the one-page doc enough for the Dean?

**Harsh asked:** does this project show application of AI in finance? i need to present it in front of my college Deen. so i want to know whether the doc you have created is sufficient enough to present it?

**Claude answered:**

The project clearly shows AI in finance, but the one-page doc alone isn't enough to present to the Dean. It works well as a handout, not as the thing you present from.

## Does the project show AI in finance? Yes

It uses five different kinds of AI on a real finance problem: post-trade operations in banks and brokers.

| Finance task | AI used |
|---|---|
| Reading broker confirmations (PDFs, emails) | Document AI: a transformer model you train yourselves |
| Matching trades to the firm's records | Machine learning that knows when it's unsure |
| Naming the type of mismatch | A classification model |
| Predicting failed settlements and money at risk | A predictive model |
| Writing notes and draft emails | Generative AI (a free LLM running locally), with a person approving |

It also touches real regulation: the EU/UK move to T+1 settlement, CSDR penalties, and audit trails. That's a stronger "AI in finance" story than most student projects.

## Is the one-pager enough for the Dean? No, for four reasons

1. **The AI is buried.** It's written for a beginner, so the AI appears only as "a small AI model" and "a free AI model". A Dean asking "where is the AI?" won't see it at a glance. The table above should be on the page.
2. **There's no "so what" in numbers.** It explains the problem but not the expected benefit: time saved per break, penalties avoided, and the fact that big vendors are already investing here. A Dean will look for impact.
3. **There's no responsible-AI angle.** Human approval, the audit trail and "never confidently wrong" are in there, but not framed as AI governance. Deans and accreditation reviewers care about this.
4. **A document isn't a presentation.** Reading from a page in front of a Dean comes across weakly.

## What I'd recommend

- **Present from the deck.** Adapt it for the Dean:
  - replace the "Questions for Dr. Guha" slide with a "Why it matters" slide (impact, market, next steps)
  - add one slide like the table above, titled "Where AI is used"
  - add one line on responsible AI
- **Hand out the one-pager**, upgraded with the "Where AI is used" table. It may need to become two pages, or I'll cut elsewhere to keep it at one.

Before I change anything, tell me three things:
1. How long do you have with the Dean, and will you present on a screen?
2. Has Dr. Guha already seen or approved the deck, so the Dean version can drop the approval questions?
3. Should the handout stay strictly one page?

**What happened next:** Harsh asked for a 4-page deck instead (problem and causes; how we solve it; where AI is used; future improvements). That deck is in `decks/dean-deck/`.
