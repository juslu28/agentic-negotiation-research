---
title: "Can AI Agents Invent a Better Way to Haggle? A Plain-Language Overview"
subtitle: "Agentic Negotiation Research, final iteration"
date: "2026-12-18"
---

::: {.callout}
In short: AI agents competed to design haggling strategies, and their pick was tested once against 124 opponents that neither side had seen. It lost to the pick of the conventional toolkit (textbook theory, published negotiation programs, common tactics and computer tuning), a strategy found by computer tuning: it kept 46.7% of the available gains ("the pie") against 53.5%, almost all of the gap coming when selling. Among strategies a person can follow from a cheat sheet, Signal Floor, designed by an AI agent, had the best balance of earnings and safety (judged after the results were in), so it is the one we suggest for a person who may buy or sell (the website's suggestion for one role can differ). This was one short competition in a simple game against computer opponents, not a verdict on AI agents in general.
:::

## What we asked, and why it matters

Imagine a program that haggles for you: it sells your bike or buys a used phone. More and more such programs will be drafted by AI. So we asked: if AI agents compete to invent haggling strategies, is their best strategy better for its user than the best one the conventional toolkit produces?

By "the conventional toolkit" we mean what people already use without AI designers: textbook bargaining theory, published negotiation programs, common haggling tactics, and computer tuning. In computer tuning, a computer takes a fixed strategy template with 26 adjustable numbers, tries thousands of settings by trial and error, and keeps the best.

"Better" meant two things: how much of the available gains a strategy keeps on average, and how much it still keeps against an opponent built specifically to beat it. We also asked whether a person can carry the strategy out without a computer.

## The game in brief

One buyer and one seller haggle over one item, with prices from 0 to 100. Each has a private number: what the item is worth to the buyer (the buyer's value) and what it costs the seller (the seller's cost); the buyer's value is always the higher one, so a deal is always possible. They take turns naming prices for at most five rounds: in each round the seller names a price (an "ask") and the buyer answers with a price (a "bid"), and either side can accept the other's latest price; either side can also walk away on its turn, which ends the game at once with no deal. The seller speaks first, but the buyer's fifth bid is the last offer, and the seller can then only say yes or no. If no deal is struck, both get nothing, and waiting costs nothing along the way.

## How we keep score: the share of the pie

The pie in a game is the gap between the buyer's value and the seller's cost: the gain a deal would create. If the buyer values the item at 70 and the seller's cost is 40, the pie is 30 price points, and a deal at 55 gives each side 15. A game without a deal gives both sides 0.

A strategy's share of the pie is what it earned on average over all its games, failed ones included, as a percentage of the average pie (33.67 price points). A tiny example: a seller plays two games, each with a pie of 30. It sells at 55 in the first (earning 15) and makes no deal in the second (earning 0). It averages 7.5 out of 30, a share of 25%, even though it split its one deal evenly.

So 50% means a strategy ended up, on average, with half of what was on the table; it does not mean every deal was split evenly. The two sides' shares add up to at most 100%; the rest is lost to failed deals (here roughly 40% to 60% of games ended in a deal). Every strategy played as buyer and as seller equally often, and we report both roles together unless we say otherwise.

## How the experiment worked

1. Practice opponents. Both sides could practice against the same 112 opponents in four groups: common tactics, published negotiation programs, strategies written by AI, and human-calibrated models (computer models of human hagglers, fitted to online haggling chats; not people).

2. The AI side. Six AI agents (AI models that write and run computer code on their own), in two teams of three, wrote strategies as code. Within a team they could read each other's code; across teams they saw only results (scores and replays of the offers), never code. They could also write attackers, opponent strategies built to beat whichever strategies were scoring best, and these were added to the scoring. In each design cycle everyone submitted, everything was scored, and the next cycle began. There were three cycles.

3. The conventional side. Four textbook strategies, published negotiation programs, common tactics, a computer search for the best "pocket rule" (a rule of three numbers, short enough to memorize), and computer tuning of the 26-number template. The tuning ran five separate times from different random starting points, and each run used about as many practice games per design cycle as the whole AI side. It, too, stopped after three cycles.

4. Choosing and locking. One rule, written down before the competition, picked each side's champion from the practice results: half the weight on the share of the pie, half on what the strategy keeps against an opponent built to beat it. The two champions and 24 other strategies kept for comparison (each AI agent's best entry, the winner of every tuning run, the textbook strategies, the Pocket Rule, and a few variants and simple tactics), 26 "finalists" in all, were then locked: we recorded a digital fingerprint of every file, which changes if even one character changes.

5. Choosing the test opponents. The 124 test opponents formed four groups that count equally. Each test group mirrors one practice group, so practicing was useful, but differs from it in its own way, from small (same tactics, new settings) to large (programs and authors never seen). Common tactics: the 12 tactic types used in practice, with new settings picked at random by a computer, kept secret until after the strategies were locked (new settings, not new designs). Published programs: 24 published programs were split 12 for practice and 12 for testing by a scrambling rule fixed before any designing began. AI-written strategies: 10 new AI authors, working in isolation and seeing only the rules, wrote 4 strategies each; they used the same kind of AI model as the AI side's agents, which may favor the AI side. Human-calibrated models: the same kind of models as in practice, fitted to a separate set of chats, plus one model built in a different way. These are not people.

6. One test. The test ran once, by a program that refuses to run a second time. The plan, including how to read the result, was decided before seeing the results; anything we looked at afterward is labeled as such below.

## What we found

### The headline

The AI side's pick, Open Floor, kept 46.7% of the pie. The conventional side's pick, the Computer-Tuned Champion, kept 53.5%. The gap is 6.8 points, and its plausible range is 5.3 to 8.4 points (a 95% range that allows for how much results varied from one test opponent to the next), so the gap is not an accident of which opponents were in the test (it does not cover running the whole competition again; see the limits below). The rule written in advance counted the AI side as better only if it was ahead by more than 3 points; it was behind by 6.8. Open Floor was also below the winner of every one of the five tuning runs.

### By opponent group

| Opponent group | Open Floor (AI pick) | Computer-Tuned Champion | Signal Floor |
|---|---|---|---|
| Common tactics | 60.9 | 62.3 | 56.1 |
| Published programs | 36.9 | 41.3 | 35.7 |
| AI-written strategies | 37.4 | 42.4 | 43.7 |
| Human-calibrated models | 51.7 | 68.1 | 63.7 |
| All four groups | 46.7 | 53.5 | 49.8 |

The gap was small against common tactics (1.4 points) and largest against the human-calibrated models (16.4 points). Published programs and AI-written strategies were the hardest groups for most strategies.

### Buyer versus seller

The private numbers are drawn the same way for both roles, but the turn order is not. The seller names the first price; the buyer makes the last offer, and the seller can only accept or refuse it. So the seller's most important decision is a yes-or-no on a take-it-or-leave-it bid.

That is where the AI pick lost. As a buyer, Open Floor was even with the Computer-Tuned Champion (52.4% against 52.8%); as a seller it was 13.3 points behind (41.0% against 54.2%). As a seller, Open Floor asks one high price every round and at the end refuses any bid below a floor about 25 points above its cost, on average. The Computer-Tuned Champion also holds a high price until late, then accepts any final bid about 10 points above its cost. Many opponents walked away from Open Floor or would not meet its floor: it closed 31% of its selling games, the champion 55%. A planned variant of Open Floor that accepts any profitable final bid reached 52.7%, but was easier to beat.

### The worst-case share

The worst-case share is what a strategy keeps against an opponent built specifically to beat it. After the strategies were locked, a computer searched for the best attacker against each one by trial and error, watching only how the strategy plays. Here too the Computer-Tuned Champion was ahead: 51.2%, against 44.9% for Open Floor (Signal Floor 48.1%, Pocket Rule 49.0%).

We also tried, and report separately, an attacker that can read the strategy's rules. It cut the Computer-Tuned Champion to 35.3%, while every strategy written by the AI agents kept 45.8% to 48.1%. So which strategy is safer depends on what the attacker knows.

### The ease-of-use rule, and why we suggest Signal Floor

We sorted the finalists into three groups: "memorize it", "one-page cheat sheet", and "needs a computer". The Computer-Tuned Champion needs a computer. Before the study, we fixed a rule of thumb: if a computer-only strategy's share is less than 10% larger than a simple one's, use the simplest such strategy. The 10% is relative, not in points: for example, 53.5% against 49.8% is 7.5% larger, a gap of 3.7 points.

We applied that rule across all finalists after the results were in. The Computer-Tuned Champion's share is 7.5% larger than Signal Floor's (3.7 points; plausible range 4.4% to 10.9% larger): most likely under the line, though slightly above it cannot be ruled out. Among cheat-sheet strategies, Signal Floor, designed by one of the AI agents, has the best balance: 49.8% of the pie and 48.1% in the worst case, and an attacker who reads its rules does no better against it than one who only watches it play (both leave it 48.1%), because its limit is meant to be visible anyway. Four cheat-sheet strategies earn slightly more, but all of them keep less in the worst case: Decoy Gate (50.6%, worst case 44.7%) and Ratchet (50.2%, 47.6%), both also designed by AI agents, and two that are much easier to beat, a textbook strategy (51.2%, worst case 35.3%) and the lenient variant of Open Floor (52.7%, worst case 39.0%). Simpler still, the Pocket Rule (three numbers to memorize, 3%, 18% and a 1-point margin, though working out each round's price is easiest with a calculator) keeps 48.1%, and 49.0% in the worst case. The champion's share is 11.1% larger (5.4 points; plausible range 4.7% to 18.1%): just over the line, though under it cannot be ruled out. That is why the rule points to Signal Floor rather than to the even simpler Pocket Rule, which is a close second.

By role, Signal Floor keeps 53.6% as a buyer and 46.0% as a seller; the Pocket Rule 51.5% and 44.8%. Like most strategies here, both do better as the buyer, who has the last word.

The HaggleLab website applies a version of the 10% rule to each role's numbers separately, a breakdown looked at after the results were in, so its suggestion can differ from Signal Floor. It suggests a simpler plan if that plan is within 10% of the best both on share of the pie and on a balance of share and worst-case share that you set with a slider, and it suggests only plans it can coach you through by hand. With its default settings ("Not sure" for the kind of opponent, a balanced slider, "Best balance"), it suggests the Pocket Rule when you are selling (as a seller, no strategy you can follow by hand comes within 10% of the Computer-Tuned Champion, so the site picks the best balance among those you can) and Decoy Gate, designed by an AI agent in this study, when you are buying. Moving the slider toward price or toward safety can change the pick.

## Why the AI side lost, and what limits the conclusion

The competition was short. The plan allowed up to eight design cycles, but the compute allowance for the AI agents ran out before anyone had submitted in the fourth. Both sides stopped after the same three cycles, so neither was cut short compared with the other. Each AI cycle was also short: cycles were announced as about two and a quarter hours, but each closed as soon as all six agents had submitted, after about 17, 12 and 7 minutes.

Computer tuning got far more trials: 1,686 million practice games over its five runs, against 182 million for the AI agents, and its champion was the best of five. Comparing the middle (median) tuning run's winner with the middle AI agent's best strategy, the AI agents gave up about 2 points of share and kept about 5 points more in the worst case.

The AI agents never saw the tuned strategies or their scores, were not told that computer tuning was their rival, and did not use the tuning tool, although it was in their workspace. So the result compares AI design with computer tuning, with this much time and computing, and says nothing about AI agents that use computer tuning as one of their tools.

The AI side's pick was also the weakest of its eight finalists. Looking back, the quick attacker search used while choosing champions overstated Open Floor's safety by about 9 points. Over the three cycles, the agents' strategies did not measurably improve against the test opponents.

The hardest test opponents for nearly everyone were two published programs, AgentK and HardHeaded, winners of an international competition for negotiating programs in 2010 and 2011, which neither side had seen. In five rounds they barely move, so most games against them end without a deal, and they earn little themselves (at most 10.5% and 23.0% against the strategies we checked): this is a mutual standoff built into how these programs behave in a five-round game, not an error in our versions of them.

Finally, there was one AI competition, so we cannot say how much a second one would differ. The human-calibrated opponents are computer models, not people. And the game is simple: one price, five rounds, no cost of waiting.

## What to try next

The most promising next step is to let AI agents learn from computer tuning: show them the tuned settings and scores, and let them run the tuning tool themselves on designs of their own. An AI side that can see the tuned strategy and submit it unchanged always has it as a fallback, so this tests whether AI agents can add anything on top of the conventional toolkit.

Other directions:

- a longer competition, with all planned design cycles, run more than once, and judged against a fresh set of unseen test opponents;
- opponents that can read your strategy, built into the main safety measure rather than reported separately;
- more complex deals: several issues at once, a cost of waiting, or haggling in conversation instead of numbers;
- tests with real people.

<div style="break-before: page"></div>

## Two cheat sheets

These come from a computer game against computer opponents. They have not been tested with people, and they are a starting point, not advice for real deals. Prices are on the game's scale from 0 to 100, and "round" means a round of haggling. The steps below are copied word for word from the website's cheat sheets.

### Signal Floor

#### If you are the buyer

Bid low early, then make two late bids spaced so that they point to your limit, and never pay more: bluffing or waiting gets the seller nothing more.

1. How it goes: there are 5 rounds. In each round the seller names a price (their ask), then you name one (your bid). Saying yes to their ask ends the haggle with a deal at that price. Your round-5 bid is your last word: the seller can only say yes or no to it.
2. Your value is the most the item is worth to you. Never pay more than that.
3. Your cap C: 60% of your value, rounded down. You never pay more than C.
4. Your low price L: 10% of your value, rounded down.
5. Your step D: C minus L, divided by 4, rounded down to a whole number.
6. Rounds 1 to 3: say yes if their latest ask is at most half your value; otherwise bid C minus 4 times D (that is L, or at most 3 points above it).
7. Round 4: say yes if their latest ask is at most 55% of your value; otherwise bid C minus 3 times D.
8. Round 5 (your last bid, take it or leave it): say yes if their latest ask is C or less; otherwise bid C.

Example with value 60: cap 36, low price 6, step 7. Bid 8 in rounds 1 to 3 (say yes to asks of 30 or less), 15 in round 4 (yes to 33 or less), and 36 in round 5 (yes to 36 or less).

#### If you are the seller

Give nothing away early, then make two late asks spaced so that they point to your floor, and never go below it: bluffing or waiting gets the buyer nothing more.

1. How it goes: there are 5 rounds. In each round you name a price (your ask), then the buyer names one (their bid); in round 1 you speak first, so there is no bid yet. Saying yes to their bid ends the haggle with a deal at that price. After the buyer's round-5 bid you can only say yes or no.
2. Your cost is the least you can sell for without losing money. Your room is 100 minus your cost.
3. Your floor F: your cost plus 40% of your room, rounded up. You never sell below F.
4. Your high price H: your cost plus 90% of your room, rounded up.
5. Your step D: H minus F, divided by 4, rounded down to a whole number.
6. Rounds 1 to 3: say yes if the buyer's latest bid is H or more; otherwise ask H.
7. Round 4: say yes if their latest bid is at least your cost plus 50% of your room; otherwise ask F plus 4 times D (that is H, or at most 3 points under it).
8. Round 5: say yes if their latest bid is F or more; otherwise ask F plus 3 times D.
9. After the buyer's last bid: say yes if it is F or more; otherwise say no (no deal).

Example with cost 40: room 60, floor 64, high price 94, step 7. Ask 94 in rounds 1 to 3 (say yes to bids of 94 or more), 92 in round 4 (say yes to bids of 70 or more), 85 in round 5 (yes to 64 or more), and say yes to a last bid of 64 or more.

<div style="break-before: page"></div>

### Pocket Rule

Start near your best price and give ground in small, shrinking steps: each round you move 18% of what is left, so you keep most of the room without stalling the deal.

#### If you are the buyer

1. How it goes: there are 5 rounds. In each round the seller names a price (their ask), then you name one (your bid). Saying yes to their ask ends the haggle with a deal at that price. Your round-5 bid is your last word: the seller can only say yes or no to it.
2. Your value is the most the item is worth to you. W: your value, rounded down. Your limit F: W minus 1 (no less than 0).
3. Round 1 figure: 3% of W.
4. Each later round's figure: the previous figure plus 18% of (F minus the previous figure). Keep every figure exact, with its decimals; a calculator helps.
5. Every round: your bid is that round's figure, rounded down (never above F). Say yes if their latest ask is no higher than that bid; otherwise make it.

Example with value 60: bids of 1, 12, 20, 27 and 33 in rounds 1 to 5, saying yes to any ask no higher than that round's bid.

#### If you are the seller

1. How it goes: there are 5 rounds. In each round you name a price (your ask), then the buyer names one (their bid); in round 1 you speak first, so there is no bid yet. Saying yes to their bid ends the haggle with a deal at that price. After the buyer's round-5 bid you can only say yes or no.
2. Your cost is the least you can sell for without losing money. W: your cost, rounded up. Your floor F: W plus 1 (no more than 100).
3. Round 1 figure: 100 minus 3% of (100 minus W).
4. Each later round's figure: the previous figure minus 18% of (the previous figure minus F). Keep every figure exact, with its decimals; a calculator helps.
5. Every round: your ask is that round's figure, rounded up (never below F). Say yes if the buyer's latest bid is at least that ask; otherwise make it.
6. After the buyer's last bid: work out one more figure the same way; say yes if the bid is at least that figure, rounded up; otherwise say no (no deal).

Example with cost 40: asks of 99, 88, 80, 73 and 67 in rounds 1 to 5; say yes to a last bid of 63 or more.

## Where to find more

- The research paper (`report/report_v2.pdf`) gives the exact rules, every change to the plan with its reason, and each number with the file it came from.
- The HaggleLab website suggests a strategy for your role and the kind of opponent you expect, explains why it works, and lets you practice against computer opponents.
- The strategy guide (`report/strategies_v2.md`) describes all 26 finalists, with cheat sheets for the 17 that a person can follow by hand.
