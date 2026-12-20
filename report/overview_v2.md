---
title: "Can AI Agents Invent a Better Way to Haggle? A Plain-Language Overview"
subtitle: "Agentic Negotiation Research, final iteration"
author: "Justin Lu"
date: "2026-12-18"
---

::: {.callout}
In short: AI agents (AI programs that write and run computer code on their own) competed to design haggling strategies. Tested once against 124 opponents that neither side had seen, their pick did clearly worse than the pick of the conventional toolkit (existing theory, programs and tactics, plus computer tuning), almost entirely when selling. For a person following a cheat sheet, we suggest Signal Floor, designed by an AI agent (a choice made after the results were in). This was one short competition in a simple game against computer opponents, not a verdict on AI agents in general.
:::

## What we asked

Imagine a program that haggles for you, selling your bike or buying a used phone; more and more such programs will be drafted by AI. So we asked: if AI agents compete to invent haggling strategies, is their best strategy better for its user than the best one the conventional toolkit produces? By that toolkit we mean what people already use without AI designers: textbook bargaining theory, published negotiation programs, common haggling tactics, and computer tuning, in which a computer takes a fixed strategy template with 26 adjustable numbers, tries thousands of settings by trial and error, and keeps the best.

"Better" meant two things: how much of the available gains a strategy keeps on average, and how much it still keeps against an opponent built specifically to beat it (its "worst-case share"). We also asked whether a person can carry the strategy out without a computer.

## The game, and how we keep score

One buyer and one seller haggle over one item, with prices from 0 to 100. The buyer privately knows what the item is worth to them (the buyer's value), and the seller what it costs them (the seller's cost); the value is always the higher one, so a deal is always possible. In each of at most five rounds the seller names a price (an "ask") and the buyer answers with one (a "bid"); either side can accept the other's latest price, or walk away, which ends the game with no deal. The seller speaks first, but the buyer's fifth bid is the last offer: the seller can only say yes or no to it. Waiting costs nothing, and without a deal both get nothing.

The pie in a game is the gap between the buyer's value and the seller's cost: the gain a deal would create. With a value of 70 and a cost of 40, the pie is 30 price points, and a deal at 55 gives each side 15. A strategy's share of the pie is what it earned on average over all its games, games without a deal included (they count as 0), as a percentage of the average pie (33.67 price points). A tiny example: a seller plays two games, each with a pie of 30. It sells at 55 in the first (earning 15) and makes no deal in the second (earning 0). It averages 7.5 out of 30, a share of 25%, even though it split its one deal evenly.

So 50% means a strategy ended up, on average, with half of what was on the table, not that every deal was split evenly. The two sides' shares add up to at most 100%; the rest is lost to failed deals (roughly 40% to 60% of games ended in a deal). Every strategy played both roles equally often, and we report both roles together unless we say otherwise.

## How the experiment worked

1. Practice opponents. Both sides could practice against the same 112 opponents in four groups: common tactics, published negotiation programs, strategies written by AI, and human-calibrated models (computer models of human hagglers, fitted to online haggling chats; not people).

2. The AI side. Six AI agents, in two teams of three, wrote strategies as code. They could also write attackers, opponents built to beat the current leaders, which were added to the scoring. In each of three design cycles, everyone submitted and everything was scored.

3. The conventional side. Four textbook strategies, published negotiation programs, common tactics, a computer search for the best "pocket rule" (three numbers, short enough to memorize; the winner is called the Pocket Rule), and computer tuning, run five separate times from different random starting points. It, too, stopped after three cycles.

4. Choosing and locking. A rule written down in advance picked each side's champion from the practice results, weighing the share of the pie and the worst-case share equally. The two champions and 24 other strategies kept for comparison, such as each AI agent's best entry and every tuning run's winner (26 "finalists" in all), were then locked with a digital fingerprint of every file.

5. Choosing the test opponents. The 124 test opponents formed four groups that count equally, each mirroring one practice group but differing from it, a little or a lot. Common tactics: the same 12 tactic types with new settings, picked at random and kept secret until the strategies were locked. Published programs: 24 published programs were split 12 for practice and 12 for testing by a scrambling rule fixed before any designing began. AI-written strategies: 10 new AI authors, working in isolation and seeing only the rules, wrote 4 strategies each; they used the same kind of AI model as the AI side, which may favor it. Human-calibrated models: the same kind as in practice, fitted to separate chats, plus one built differently.

6. One test. The test ran once, by a program that refuses to run again. How to read the result was decided before seeing the results; anything we looked at afterward is labeled as such.

## What we found

The AI side's pick, Open Floor, kept 46.7% of the pie; the conventional side's pick, the Computer-Tuned Champion, kept 53.5%. The gap of 6.8 points has a plausible range of 5.3 to 8.4 points (a 95% range allowing for how results varied between test opponents, not for rerunning the whole competition). The rule written in advance needed the AI side to be ahead by more than 3 points to count as better. Open Floor was also below the winner of every one of the five tuning runs.

| Opponent group | Open Floor (AI pick) | Computer-Tuned Champion | Signal Floor |
|---|---|---|---|
| Common tactics | 60.9 | 62.3 | 56.1 |
| Published programs | 36.9 | 41.3 | 35.7 |
| AI-written strategies | 37.4 | 42.4 | 43.7 |
| Human-calibrated models | 51.7 | 68.1 | 63.7 |
| All four groups | 46.7 | 53.5 | 49.8 |

By opponent group, the gap was small against common tactics (1.4 points) and largest against the human-calibrated models (16.4 points).

By role, the gap came almost entirely from selling, where the key decision is a yes-or-no on the buyer's take-it-or-leave-it last bid. As a buyer, Open Floor was even with the Computer-Tuned Champion (52.4% against 52.8%); as a seller it was 13.3 points behind (41.0% against 54.2%). At the end, Open Floor refuses any bid below a floor about 25 points above its cost, on average; the champion accepts any final bid about 10 points above its cost. Many opponents walked away or would not meet Open Floor's floor: it closed 31% of its selling games, the champion 55%.

For the worst-case share, a computer searched by trial and error, after locking, for the best attacker against each strategy, watching only how it plays. The champion was ahead here too: 51.2%, against 44.9% for Open Floor. An attacker that can read the strategy's rules, reported separately, cut the champion to 35.3%, while every strategy written by the AI agents kept 45.8% to 48.1%. So which strategy is safer depends on what the attacker knows.

### Which strategy we suggest for a person

We sorted the finalists into "memorize it", "one-page cheat sheet", and "needs a computer"; the Computer-Tuned Champion needs a computer. Before the study, we fixed a rule of thumb: if a computer-only strategy's share is less than 10% larger than a simpler one's (10% of the simpler one's share, not 10 points), use the simplest such strategy.

Applied across all finalists after the results were in, the rule points to Signal Floor. The champion's 53.5% is 7.5% larger than Signal Floor's 49.8%, a gap of 3.7 points (plausible range 4.4% to 10.9% larger): most likely under the line, though slightly above it cannot be ruled out. Signal Floor also keeps 48.1% in the worst case, the best balance among cheat-sheet strategies, even against an attacker who reads its rules, because its limit is meant to be visible anyway. The simpler Pocket Rule keeps 48.1%, and 49.0% in the worst case, but the champion's share is 11.1% larger (plausible range 4.7% to 18.1%): just over the line, though under it cannot be ruled out, so it is a close second. By role, Signal Floor keeps 53.6% as a buyer and 46.0% as a seller; the Pocket Rule 51.5% and 44.8%.

The HaggleLab website applies the 10% rule to each role separately (a breakdown looked at after the results were in), with a slider for how much you value worst-case share. With its default settings it suggests the Pocket Rule for selling (as a seller, no strategy you can follow by hand comes within 10% of the champion, so it picks the best balance among those) and Decoy Gate, also designed by an AI agent, for buying.

## Why the AI side lost, and what limits the conclusion

The competition was short. The plan allowed up to eight design cycles, but the compute allowance for the AI agents ran out before anyone had submitted in the fourth. Both sides stopped after the same three cycles, so neither was cut short relative to the other. Each cycle, announced as about two and a quarter hours, closed once all six agents had submitted: after about 17, 12 and 7 minutes.

Computer tuning got far more trials (1,686 million practice games over its five runs, against the AI agents' 182 million), and its champion was the best of five. Against the middle (median) tuning run's winner, the middle AI agent's best strategy gave up about 2 points of share and kept about 5 points more in the worst case. The AI agents never saw the tuned strategies or their scores, were not told that tuning was their rival, and did not use the tuning tool, although it was in their workspace. So the result compares AI design with computer tuning at this much time and computing, not AI agents that use tuning as a tool.

The AI side's pick was also the weakest of the eight AI-designed finalists: looking back, the quick attacker search used while choosing champions overstated Open Floor's safety by about 9 points. Over the three cycles, the agents' strategies did not measurably improve against the test opponents.

The hardest test opponents for nearly everyone were AgentK and HardHeaded, winners of an international competition for negotiating programs in 2010 and 2011. In five rounds they barely move, so most games against them end without a deal and they earn little themselves (at most 10.5% and 23.0% against the strategies we checked): a standoff built into how they behave, not an error in our versions of them.

Finally, with one AI competition we cannot say how much a second would differ; the human-calibrated opponents are computer models, not people; and the game is simple: one price, five rounds, no cost of waiting.

## What to try next

The most promising next step is to let AI agents learn from computer tuning: show them the tuned settings and scores, and let them run the tuning tool on their own designs. As they could always submit the tuned strategy unchanged, this tests whether AI agents can add anything on top of the conventional toolkit. Other directions: a longer competition with all planned design cycles, run more than once against fresh unseen test opponents; attackers that can read your strategy, built into the main safety measure; more complex deals (several issues, a cost of waiting, or haggling in conversation); and tests with real people.

<div style="break-before: page"></div>

## Two cheat sheets

These come from a computer game, untested with people: a starting point, not advice for real deals. Prices use the game's 0-to-100 scale; the steps are copied word for word from the website.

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

- The research paper (`report/report_v2.pdf`): exact rules, every change to the plan, and the source of each number.
- The HaggleLab website: a strategy for your role and expected opponent, why it works, and practice against computer opponents.
- The strategy guide (`report/strategies_v2.md`): all 26 finalists, with cheat sheets for the 17 that a person can follow by hand.

*How this was made:* AI agents did the research and wrote this overview, under the author's direction and review. The paper's section "Author contributions and use of AI" gives the details.
