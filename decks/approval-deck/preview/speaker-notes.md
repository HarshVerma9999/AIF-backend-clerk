# Speaker notes: E-Clerk: AI Back-Office Clerk for Trading

## Slide 1 (cover)

(20 seconds) Our assigned topic is the back-office e-clerk in trading. Our project is called E-Clerk: an AI clerk that does the checking work after every trade, and is designed never to hide a problem by guessing. In the next five minutes: the problem, exactly where our topic sits, what we build on top, how we prove it works, and what we need from you today.

## Slide 2 (problem)

(35 seconds) After every trade, the broker sends a confirmation, usually a PDF or an email, each broker in its own layout. A back-office clerk must check that it matches our own records before settlement, when cash and shares actually swap. Step 3 is where it breaks: mismatches, called breaks, are chased by hand in Excel and email. Two reasons this matters now: on 11 October 2027 the EU and UK move to T+1, so there is only one day to fix problems. And in the EU, firms already pay over 70 million euros a month in penalties for late matching and failed settlement, per the ECB’s 2023 T2S report.

## Slide 3 (core)

(40 seconds) This is the key slide. The highlighted panel is our assigned topic, exactly: a back-office e-clerk. It does the clerk’s job in four steps: read the broker’s document, match it to our own record, diagnose any mismatch with evidence, and draft the fix. Then a human approves; nothing is ever sent or booked without a person. That loop is the core, and it gets most of our effort. The dashed row underneath is what we add on top of the core to make it stronger and to connect it to the rest of the course. I’ll come back to those in a moment.

## Slide 4 (how)

(40 seconds) The core has four AI helpers. The Reader pulls the trade details out of each broker document; it’s a small transformer model we train ourselves, and we test it on document layouts it has never seen. The Matcher pairs each confirmation with our own record, using exact rules first and a learned model for the harder cases. The Detective names each mismatch, such as wrong price, wrong quantity, wrong fees, missing or duplicate trade, and shows the evidence. The Assistant is a free open-source language model running on our own laptop; it writes the note for the clerk and drafts the email to the broker. It cannot approve, send or change any number: all arithmetic is plain code. A person approves, and everything is logged.

## Slide 5 (rule)

(30 seconds) This is what makes our approach different. Most automation tries to match as much as possible. For a clerk, the worst error is a wrong automatic match, because it hides a real problem that nobody will look at again. So our Matcher has three answers, not two: matched, only when very sure; not matched; and not sure, which goes to a person. We report the false-match rate as our headline number and keep it near zero.

## Slide 6 (ontop)

(35 seconds) On top of the core we add four modules. The Fail forecaster warns which trades are likely to fail before the deadline, and how much money is at risk. The Risk and stress view shows exposure to each counterparty and runs what-if scenarios. The Anomaly watch flags typing mistakes, off-market prices and duplicates. The Fee checker compares what each broker charged with the agreed schedule. To be honest about coverage: outcome A, AI and LLMs in finance, is covered fully by the core; B, C and D are covered in part through these add-ons. We would like to confirm that is acceptable.

## Slide 7 (proof)

(35 seconds) No bank will share real trade data, so we build a Trade World Simulator, like a flight simulator for the back office. It creates a realistic EU and UK trading firm: shares in full, and FX confirmations in a lighter form, with real security identifiers, market holidays, T+1 rules and different broker document layouts. We plant the mistakes ourselves, so we know every right answer. To avoid fooling ourselves, models are tested on layouts and counterparties they never saw, against simple rules and a prompted LLM. We also run a timed clerk test, Excel versus E-Clerk, and a back-office professional reviews how realistic the simulator is.

## Slide 8 (scope)

(30 seconds) Here is the whole project on one slide. Must and Should are the core e-clerk: the Reader, the Matcher and the control-room app first, then the Detective, the Assistant and light FX support. Could is the add-ons on top; if time runs short we cut from that column, and the core still stands. We deliberately won’t build flashy 3D visuals, real bank connections, anything that acts without a person, or trading advice. CFD brokers are a large phase-two market, not part of this prototype. Everything is free and open-source and runs on a laptop.

## Slide 9 (next)

(30 seconds) We work in six milestones, from an approved proposal to a rehearsed demo, with the interim and final reports landing at milestones 3 and 5. Work will be split across the four of us once the scope is approved. We have four questions for you today: do you approve the core e-clerk plus the four add-ons; is full coverage of outcome A and partial coverage of B to D acceptable; what are the final submission dates and formats; and may we use AI coding assistants if we declare them in the report? Thank you.

