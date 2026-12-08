# 6. Which machine-learning models does the Matcher use?

**Harsh asked:** when you say machine learning in second point, which models are going to be used for it

**Claude answered:**

The Matcher uses **three models in a chain**, plus some plain rules before and after them. Here they are in plain English.

## Step 1: Exact rules (no AI)
If the security ID, date, buy/sell, quantity and price all agree exactly, it's a match. This should handle most trades instantly, and it's 100% explainable. AI is only used on what's left over.

## Step 2: Find likely candidates (fuzzy matching, no training)
For each leftover confirmation, we shortlist the few records that could be its partner: same security, nearby date, same side. Names are compared with **fuzzy text similarity** (the RapidFuzz library), so "HDFC Sec" and "HDFC Securities Ltd" count as close.
*Why:* comparing every confirmation with every record would be slow and noisy.

## Step 3: The pair scorer, the main ML model
For each candidate pair, we compute simple comparison features:
- price difference, quantity difference and difference in total cash amount
- days between the dates
- how similar the names and reference numbers are
- whether the fees match

Three models then give a score for "same trade or not", and we report all three honestly:

| Model | Role | Why |
|---|---|---|
| **Logistic regression** | Simple baseline | The bar the others must beat |
| **LightGBM** (gradient-boosted trees) | **Main model** | The strongest kind of model on this sort of table data. It's fast on a laptop, and we can show *why* it decided, using SHAP explanations |
| **Small transformer cross-encoder** (fine-tuned MiniLM or DistilBERT) | Deep-learning comparison | Reads the two records as text, so it handles messy names and references well. This is the approach of the research paper "Ditto" (2020) on entity matching |

**Honest expectation:** on clean numeric fields, LightGBM will probably win. The transformer may win when names and references are messy. Either result is fine, because the comparison itself is what earns the "Application of Techniques" marks.

## Step 4: Make the scores trustworthy (calibration)
A raw model score of 0.9 doesn't automatically mean "90% likely". We adjust the scores with **isotonic regression** so they become real probabilities. This step is what makes "never confidently wrong" possible.

## Step 5: Three answers instead of two
Two cut-off points turn each probability into an answer:
- above the high cut-off: **Matched**
- below the low cut-off: **Not matched**
- in between: **Not sure, a person checks**

We set the high cut-off so the false-match rate stays close to zero, and report how many cases go to people as a result.

## Step 6: Final pairing (plain algorithms)
- **One-to-one:** the **Hungarian algorithm** makes sure no record gets matched twice.
- **Split orders**, where one trade arrives as several confirmations: a small search checks which confirmations add up to the full quantity.

## How the Detective fits in
The Detective is not a separate project. It's a second LightGBM model that uses **the same features** to predict the *type* of mismatch: price, quantity, fees, date, account details, missing or duplicate.

**Everything above is free:** scikit-learn, LightGBM, RapidFuzz, Hugging Face and SHAP, all running on a laptop.

So the deep-learning showcase is the Reader. The Matcher's main innovation is calibration plus the three-answer design, not the size of the model.
