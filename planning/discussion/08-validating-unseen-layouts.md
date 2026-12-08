# 8. How do we validate "tested on layouts the AI never saw"?

**Harsh asked:** how can we validate the part where you say "tested on layouts the AI never saw"

**Claude answered:**

You prove it by **splitting the data by layout, not by document**, locking the test set early, and showing the results side by side. Here's how, step by step.

## 1. Split by layout, before generating any data
The simulator produces confirmations from a set of broker layouts, say **10**. Before anything is trained, we assign whole layouts to groups:
- **7 layouts → training.** The AI learns from these.
- **1 layout → tuning.** Used to adjust settings.
- **2 layouts → final test.** The AI never sees these until the end.

**The common mistake to avoid:** mixing all documents together and splitting them randomly. Then the "test" documents share layouts with the training documents, and the score is inflated.

## 2. Make the unseen layouts genuinely different
A test layout that is just a recoloured training layout proves nothing. The test layouts should differ in:
- **field labels:** "Qty" vs "Nominal" vs "No. of shares"
- **date and number formats:** 24/11/2026 vs Nov 24, 2026; 1,000.50 vs 1.000,50
- **structure:** a table vs free-text email, a different field order, multi-page documents
- **quality:** clean PDF vs scanned with noise

**Strongest version:** the test layouts are designed by **a different team member** who never looked at the training templates, using publicly available sample trade confirmations and the SWIFT confirmation format (MT515) as references.

## 3. Lock the test set
- Generate the test documents once, early, and save them with a fingerprint (a checksum) in the repo.
- Evaluate on them **once, at the end**. Tuning against the test set would quietly break the "never saw" claim.
- Automated checks then confirm that no layout ID, counterparty name or template text from the test set appears in the training data.

## 4. Run "leave-one-layout-out" (the strongest proof)
Train on 9 layouts and test on the 10th. Repeat 10 times, so every layout gets a turn as the unseen one. This gives an **average and a spread**, so nobody can say we got lucky with the two layouts we picked.

## 5. Report the gap honestly

| Model | Seen layouts | Unseen layouts |
|---|---|---|
| Hand-written rules | high | expected to collapse |
| Prompted LLM | to measure | to measure |
| Our trained Reader | high | expected to drop a little |

The table gets filled with our measured scores, per field and per whole document. Accuracy will drop on unseen layouts, and showing that drop *is* the proof. It also shows why AI beats rules here: rules break the moment a broker changes its layout.

## 6. Two extra checks that make it convincing
- **A hand-made "real-looking" set:** 20–30 confirmations typed up by the team from public sample documents, never produced by the simulator. This tests whether the model only learned the simulator's habits.
- **A live demo moment:** the examiner names some field labels and a date format, we build a brand-new layout on the spot, and E-Clerk reads it.

## One honest caveat
"Never seen" still means synthetic layouts we designed, not real bank documents. So the slide should say exactly what we did: **"Tested on broker layouts held out from training."** Avoid any claim that sounds like real-world proof. The back-office contact can then judge whether our layouts look like the real ones.

Want me to update the wording on slide 2 to match?

**Harsh replied:** yes update it

The Dean deck was updated to say "tested on broker layouts held out from training". The later data plan (`planning/blueprint/03-data-plan-real-and-synthetic.md`) goes further: hold out layouts, counterparties and one break type, and report simulated and real results as two separate numbers.
