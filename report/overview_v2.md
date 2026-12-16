---
title: "Can AI Agents Invent a Better Way to Haggle? A Plain-Language Overview"
subtitle: "Agentic Negotiation Research, iteration 2 (the final iteration)"
date: "2026-12-16"
---

::: {.callout}
**In one paragraph.** We asked whether AI agents, competing with each other to design haggling strategies, would find a better strategy than an ordinary automated search finds when each of its runs gets as much practice as the whole AI league. **They did not.** Against 124 test opponents that no designer had seen, the AI agents' chosen strategy kept 46.7% of the available gains from trade, and the automated search's chosen strategy kept 53.5%. The gap, 6.8 points, has a plausible range of 5.3 to 8.4 points, so it is not a fluke of the test. The search's strategy was also harder to take advantage of by a tailored attacker built from trial and error. The AI agents' strategies were easier to follow by hand, though, and one of them, **Signal Floor**, has the best balance of gains and robustness among the strategies here that a person can carry out with a cheat sheet (an after-the-fact finding).
:::

## What we asked

Imagine a program that haggles for you: it sells your bike, or buys a used phone. Who writes such programs? Increasingly, AI does. So we asked: if AI agents compete to invent haggling strategies, is their best strategy better for its user than the best strategy found without AI designers? "Better" means two things, the two measures the project's owner asked for:

- **Surplus:** how much of the gains from trade you keep. We count it as a **share of the pie**: the pie is the gap between the most the buyer would pay and the least the seller would accept. Getting 50% means striking every deal and splitting it evenly. No money is involved anywhere.
- **Exploitability:** how much you still keep when an opponent studies your strategy and builds an attack against it.

We also asked how easy each strategy is for a person to carry out, and applied the owner's rule of thumb: if a computer-only strategy earns less than 10% more than a simple one, use the simple one.

## The game

One buyer and one seller haggle over one item. Each has a private number: what the item is worth to the buyer, and what it costs the seller. The buyer's number is always the higher, so a deal is always possible. Prices run from 0 to 100. They take turns: each names a price once per round, for at most five rounds, and either side can accept the other's offer or walk away. Waiting costs nothing, so a lot happens in the last round. Every strategy plays as buyer and as seller equally often.

## What we did

- **The AI side.** Six AI agents, in two teams ("islands") of three, wrote strategies as computer code. Within a team they could read each other's code; across teams they saw only results. They could also submit attackers aimed at the leaders. They had three rounds of competition ("generations"); a usage limit stopped a fourth.
- **The non-AI side.** An automated search tuned a 26-number strategy, five times from different random starts, each run with as much practice as the whole AI league. We also searched for the best three-number "pocket rule", and included strategies from bargaining theory, published negotiation programs and common haggling tactics.
- **Choosing fairly.** Both sides' winners were picked by the same rule on practice opponents (half surplus, half robustness to attackers), then locked with digital fingerprints before the test opponents were revealed.
- **The test.** 124 opponents that no designer had seen: new versions of common tactics, published negotiation programs, strategies written by ten separate AI authors, and **human-calibrated opponents, which are computer models fitted to online haggling chats, not people**. The test ran once, by a program that refuses to run twice. The plan was written down and reviewed before the experiment started ("pre-specified"; it was not filed with an outside registry).

## What we found

- **The AI agents' pick lost.** Their strategy ("Open Floor") kept 46.7% of the pie; the search's pick ("Search Champion") kept 53.5%. By the rule fixed in advance, that is "no meaningful advantage", in the worse direction. It was below the best strategy from each of the search's five random starts.
- **Where it lost.** Almost all of the loss came when it was **selling** (13.3 points; as a buyer it was even). It lost most against the human-calibrated models (16.4 points). As a seller, Open Floor asks one high price every round and refuses a final offer below a fixed floor. Many opponents simply walked away. A version that accepts any profitable final offer would have earned almost as much as the search's pick, but would have been easier to exploit.
- **Robustness.** Against attackers found by trial and error, the search's pick kept 51.2% and the AI pick 44.9%, even though only the AI agents got extra feedback about such attackers during the competition. But an attacker that reads the program's code (reported separately) cut the search's pick to 35.3%, while the AI agents' strategies with a readable floor kept 46 to 48%. So which strategy is "harder to exploit" depends on what kind of attacker you face.
- **Did the AI agents learn?** Not measurably. Their scores against fresh attackers were flat over the three generations, and their later leaders were not better on the test opponents. They did learn a real lesson: hiding your floor does not help against a careful attacker; what counts is where your floor is. But they all converged on similar "high price, fixed floor" designs, and these lost deals to opponents who walk away.
- **The hardest opponents** for nearly everyone were two published programs, AgentK and HardHeaded, which left most strategies with almost nothing.

::: {.callout}
**Was that a fair test of the AI agents?** Fair in the sense we fixed in advance: same game, same practice opponents, same scoring and selection rule, and each search run got as much practice as the whole AI league. But the AI agents could not simply "learn the search": they never saw its strategies or scores, were not told a search was their rival, and did not run the search tool sitting in their workspace. The search side also had five runs and kept the best, spent about nine times the AI agents' practice games, and the agents' three rounds lasted only 7 to 17 minutes each before a usage limit ended the competition. Compared with a typical search run, the AI agents' best strategies, taken at the median, gave up about 2 points of surplus for about 5 points of robustness (medians of the six agents' bests against the five search runs' winners), and a code-reading attacker hurt the search's pick more than any AI strategy. So the result says AI design *instead of* search, at this budget, did worse; it does not say AI agents cannot beat search. Letting AI agents build on the search's results is the natural next test. (After-the-fact check; details in the paper, section 9.)
:::

## What a person could do when haggling under these rules

*These recommendations come from a computer simulation of one simple game, against computer opponents (some modelled on online chats). They are not tested on people. They are a starting point, not advice for real deals.*

The best strategy overall (the Search Champion) needs a computer. Applying the owner's 10% rule across all strategies (an after-the-fact analysis), the best one a person can follow from a cheat sheet is **Signal Floor**, written by one of the AI agents. It keeps 49.8% of the pie and 48.1% against its best attacker. The Search Champion earns about 7.5% more (plausible range 4.4% to 10.9%, so possibly just over the 10% line).

Your **room** is the distance from your own limit to the end of the price range: for a seller with cost 40, the room is 60 (from 40 up to 100); for a buyer with value 60, it is 60 (from 60 down to 0).

**Signal Floor as a seller** (example: your cost is 40, so your room is 60):

1. Your floor is your cost plus 40% of your room (40 + 24 = 64). Never sell below it. (Round every price you work out in your favour: up when selling, down when buying.)
2. Rounds 1 to 3: ask your cost plus 90% of your room (94). Accept only a bid that high.
3. Round 4: come down a little (92); accept a bid of at least cost plus half your room (70).
4. Round 5: come down a little more (85); accept a bid at or above your floor (64).
5. After the buyer's last bid: accept if it is at or above your floor, otherwise walk away.

(A step is a quarter of the gap between your high ask and your floor, rounded down: here 7 points. Your round-4 ask is your floor plus four steps (64 + 28 = 92) and your round-5 ask your floor plus three steps (85). A careful opponent can work out your floor from them; that is deliberate, because the floor is what protects you.)

**Signal Floor as a buyer** (example: your value is 60):

1. Your cap is 60% of your value (36). Never pay more.
2. Rounds 1 to 3: bid low (8); round 4: bid a little more (15); round 5: bid your cap (36). (A step is a quarter of the gap between your cap and 10% of your value, rounded down: (36 − 6) / 4, so 7. Your low bid is your cap minus four steps, your round-4 bid your cap minus three steps.)
3. Accept an ask at or below half your value (30) in rounds 1 to 3, 55% (33) in round 4, and your cap in round 5.

**If you want something even simpler: the Pocket Rule** (three numbers, almost as good: 48.1% of the pie, 49.0% against its best attacker). Your walk-away price is your cost rounded up (seller) or your value rounded down (buyer); your floor is one point better. Open just inside your end of the range: 3% of the way from it toward your walk-away price. Each round, move 18% of the remaining distance toward your floor, measured from your exact previous figure rather than the rounded price you said, and round each price you say in your favour. Accept any offer at least as good as the one you were about to make (after the buyer's last bid, a seller compares it with the ask it would make next).

Descriptions of all 26 strategies, with cheat sheets for the 17 that a person can follow by hand (tiers 1 and 2), are in `report/strategies_v2.md` and on the HaggleLab guide page.

## What is not known

- **How people would do.** The human-calibrated opponents are models of online chats without a five-round limit, not people.
- **Whether a second competition would come out differently.** There was one AI competition and one search run. We cannot tell how much the AI result would vary if repeated.
- **Whether more time would help.** The AI agents had three generations, out of up to eight allowed.
- **The worst-case attacker.** Our attackers are searches of fixed effort; a stronger attacker could do more damage, and the code-reading attacker already changed the ranking.
- **Other haggling situations.** With a risk that talks collapse, with deals that are sometimes impossible, or with conversation instead of numbers, the answers could differ.

## Where to read more

The full paper (`report/report_v2.pdf`) has the exact rules, all eight departures from the plan, and every number with the file it came from. The first iteration of this project (`report/report.md`) also found no clear advantage for the AI-designed strategy over the automated search once all five search runs were considered.
