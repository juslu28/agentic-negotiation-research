---
title: "Can an AI Invent a Better Haggler? A Plain-Language Overview"
subtitle: "Agentic Negotiation Research (all tests are complete)"
date: "Draft of 2026-12-02"
---

::: {.callout}
**In one paragraph.** We asked whether AI "research agents" can invent haggling programs that win more for the person they work for than the best programs that automated search or textbook theory can produce, even against opponents the inventors never met, and whether a program that wins can still be tricked. In the main test the AI's program did win, by a small amount: about 0.65 points per game on a scale where striking every deal worth making and splitting the gains evenly would give each side about 8.3, with a plausible range of 0.19 to 1.10; against only the opponents the AI side had no known edge on, it was 0.71 (0.07 to 1.36). The lead was smaller against other automated-search programs, was gone when the breakdown risk was doubled, and against attackers built by a fixed-effort search (a descriptive measure), the AI's program kept about the same share of its earnings as the automated-search program chosen by the same rule (about 43%) but less than the other four automated-search programs (about 70%). A weaker test, against a simple opponent that makes one take-it-or-leave-it offer per game, gave a very different picture, in the AI program's favour, so we do not combine the two.
:::

## What we asked

Imagine you hand a program the job of haggling for you: buying a used bike, or selling a sofa. The program talks to another program that is haggling for someone else. Who writes such a program? Increasingly, the answer is another AI.

So the question is this. If AI research agents (AI systems that write and improve code on their own) compete to invent the best haggling program, is the winner better for its user than the best program we could get without AI inventors? "Better" means it earns its user more *surplus*, which is the gap between the price you pay or receive and the most you would have paid or the least you would have accepted. We count surplus in "price points", the game's own units. No real money is involved anywhere in this study.

There is a second half to the question. Suppose someone builds a program specifically to take advantage of your delegate. How much of the surplus survives? We call a delegate *exploitable* when a challenger who has studied it can make it earn noticeably less.

## Why it matters

Programs that negotiate for people are arriving. Whether they serve their users well matters in three ways.

- **Fair comparison.** It is easy to claim "AI found a clever strategy" after testing only against opponents it was trained on. A strategy can look brilliant simply because it memorized its practice partners.
- **Safety from being exploited.** A delegate that is easy to trick costs its user in the real world. A delegate that never makes a deal is impossible to trick, yet it is useless. So we always report how much a delegate earns *and* how easily it is exploited, never one without the other.
- **A sober baseline.** Automated search, which tries thousands of variations and keeps the best, is cheap and strong. If the AI inventors only match it, that is worth knowing.

## How the experiment was set up

**The game.** One buyer and one seller haggle over a single item. Each has a private number: what the item is worth to the buyer, and what it costs the seller. They take turns making offers, up to 20 offers. After each rejection there is a 5% chance the talks collapse, so dragging things out has a price. The programs may not look at the other side's private number, only at the offers made so far. Each program plays both the buyer and the seller, so that going first or last does not decide the winner.

**The AI side.** Four AI research agents each received a different design philosophy: game theory, learning about the opponent, evolution-style learning, and probing the opponent with test offers. Over five rounds ("generations") they wrote programs, played them against many practice opponents, saw the results, and improved. After each round, an automated challenger tried to exploit the current leader.

**The non-AI side.** We gave a matched number of practice games (in each round, each of its four search lines got as many as the busiest AI agent used) to an automated search that tweaks the settings of a 26-knob program family, repeated with five different random starts. We also included carefully tuned simple strategies, strategies derived from bargaining theory, and published negotiation programs. The best of all of these, chosen by the same rule as the AI winner, is the "strongest non-AI comparator".

**The practice opponents.** The AI agents trained against 46 practice opponents: classic strategies, theory-based programs, published agents and "human-calibrated" opponents. Be careful with that last term. These opponents are *not people*. They are programs whose behavior is fitted to part of a public collection of 6,682 role-play haggling chats (called CraigslistBargain). They are stand-ins for human haggling, and the fitting involves assumptions we disclose in the paper.

**The firewall.** This is the most important design feature. The AI agents were never allowed to see the final test opponents, or the data those opponents are built from. They worked in isolated folders, every action was scanned afterwards for any attempt to look (the scans found nothing), and each game run was recorded in a ledger with a fixed budget.

**Why unseen opponents matter.** A student who memorizes last year's exam may ace it and fail a new one. The best AI program contains much knowledge of its 46 practice opponents: it recognizes many by their first offers and responds in a way tuned to each. That is allowed, but it might not carry over. So we built a separate set of 92 test opponents that did not exist until the winners were locked:

- 36 profiles fitted to *different* chats than the practice ones (12 groups, six kinds of item each split by a low or high buyer target, each group in three versions, one version designed by a separate agent and kept sealed);
- 40 programs written by ten other AI authors, each with a secret design philosophy, who worked only after the winners were locked and never saw them;
- 16 programs re-implemented from eight published negotiation designs, kept secret until the lock.

**Locking and testing once.** Before the test opponents were created, we "froze" the winners: we recorded a fingerprint (a hash) of every strategy file so any later change would be detected. The final test is run once by a program that refuses to run a second time. We say "pre-specified", not "pre-registered": the plan was written down and reviewed by independent agents before the experiment started, but it was not filed with an outside registry.

## What happened during discovery

The AI search ran from 29 November 2026 and was cut off on 30 November at a deadline fixed in advance, after five complete generations. Usage limits on the AI service paused the agents for hours at a time. Because the stop came from the clock and not from the search having settled down, we call it "deadline-stopped", not "converged".

- **The leader kept changing.** The game-theory agent's program led first, then the opponent-modeling agent's, and from the third round on the probing agent's programs led.
- **On the practice opponents the AI won.** The final AI winner ("A\*") scored 7.75 price points per game; the strongest non-AI comparator ("C\*", a program found by the automated search) scored 6.64. Those scores are on opponents the AI agents could study, so they were never the real test.
- **The automated search was steady.** Its five random starts ended within 0.03 points of each other on the practice opponents.
- **A tailored attacker cut the leader down.** Every round, an automated challenger found a program that cut the leader's surplus from roughly 7.5 on the practice opponents to between 2 and 3.2 points against the challenger.

**What went wrong along the way.** We list the main ones here (the paper reports every one), because they matter for trust.

- All agents were told to use one shared scratch folder, so two agents' temporary files collided. Nothing meaningful crossed between them, and we fixed it for every later round.
- Our own scoring code had two bugs, found at the first round and fixed, and the exploit-measuring tool crashed once on a program that never makes any deal (fixed, with a new test).
- Planned AI challengers for rounds 2 to 5 were not completed, because usage limits left room only for the main agents.
- A group of published agents was left out of the first winner-selection run; scored afterwards in the same way, the best was well below the automated search's best, so nothing changed. One automated-search run was restarted after a budget-counting error and reproduced its first round exactly.
- An agent building a test opponent accidentally stopped other agents' safety checks by killing processes too broadly. No strategy information changed hands, and the checks were re-run.
- To finish in the time the owner set, the later work used a smaller AI model than the discovery did, so the AI-written test opponents may be a little weaker.
- During the final test, the exploit-measuring step was interrupted seven times (two memory problems and five restarts of its computer) and lost many hours. We added saving after each program and resumed it each time, keeping finished parts, with the same seeds and budget; the recomputed first result matched the one logged before.

## What the main test found

The final test compares A\* with C\* on all 92 test opponents. All numbers are price points per game; the "plausible range" is a 95% interval that takes into account how much results differ from one opponent to the next.

- **The AI's program won, by a small margin.** A\* earned 7.03 and C\* 6.38, a lead of **0.65** (plausible range **0.19 to 1.10**). By our pre-written rule that counts as a clear win, because the range is above zero. But we had also said that anything under 0.5 is too small to call meaningful, and the range reaches below that, so we cannot claim a meaningful lead.
- **It depends on which automated-search run you compare with.** C\* came from the first of five automated-search runs, and it happened to be the weakest of the five on the test opponents. Against the best programs from the other four runs, the AI's lead was only about **0.25 to 0.28**. Averaged over all five runs it was 0.34, with a range that just touches zero (−0.00 to 0.68).
- **It beat every other kind of program too.** Against the best tuned simple strategy, tuned adaptive strategy, theory-based program and published agent, the lead was **0.83 to 1.07** each time.
- **Where the lead came from.** It was positive against all three groups of test opponents, but uneven. Against the human-calibrated profiles it was small (**0.28**; all 12 groups favoured the AI program, and the sealed, structurally different version gave only 0.13). Against the programs written by other AI authors it was **0.36** and cannot be told apart from zero (ahead of six authors' programs, behind four). Against the re-implemented published agents it was the largest, **1.30**, but also the most uncertain (0.00 to 2.60). Keeping only the opponents the AI side had no known edge on (the sealed profile version and the re-implemented published agents, leaving out the other AI authors' programs, which might share the discovery agents' habits), the lead stays at 0.71 (0.07 to 1.36).
- **What helped it.** We switched off three parts of A\* one at a time. Each made it worse; its end-game rules mattered most (a drop of 0.91) and its adjusting to the opponent next (0.73).
- **It shrank outside the practice setting.** On the practice opponents A\* led C\* by 1.1; on the test opponents the lead was 0.65. And when the chance of talks collapsing after a rejection was doubled from 5% to 10%, the lead disappeared (0.08, range −0.16 to 0.32), though with no collapse risk it was much larger (2.26).

## Can it be tricked?

This is the second half of the question. After the programs were locked, a fixed-effort search built attackers against each one (thousands of variations of an opponent program, plus one that may read the program's code), each trying to earn as much as possible for itself. The score below is what the attacked program still earns per game against the attacker that earned the most for itself (not always the one that hurt it most: another left the AI's program 2.78). It is descriptive, not a test, and covers all 24 programs.

- **The AI's program** (A\*) still earns **3.00**, out of the 7.03 it earns on the test opponents, about 43%.
- **The automated-search program chosen by the same rule** (C\*) still earns **2.74**, out of 6.38, also about 43%. The two end up almost level (0.26 apart), and by the yardsticks we fixed in advance neither is hard to trick: each keeps less than it earns against a copy of itself, and far less than a program that simply posts one fixed price, which earns 8.18 against attackers built for it the same way (but only 5.30 on the test opponents).
- **The other four automated-search programs** keep **4.71 to 4.94**, about 70% of what they earn. After each is attacked, the AI's program keeps **1.7 to 1.9 points less** than they do, although it earned about 0.25 to 0.28 more on the test opponents. The three other AI programs from the discovery all keep less than the AI's program (1.3 to 2.0). Weighing what each program earns on the test opponents against what it keeps after the attack, four programs are not beaten on both counts: the AI's program, one other AI program, one of the other four automated-search programs and the posted-price program. C\* is beaten on both counts by all four other automated-search programs and, narrowly, by the AI's program.

The attackers come from a search of fixed effort, so these numbers may understate the damage a clever attacker could do. On a shortened, 4-offer version of the game, where the best attack can be calculated exactly, the search found almost the best attack against C\* but a clearly weaker one against the AI's program. The exact attack would have left the AI's program about the same in one role but about 0.5 less in the other, so in that short game the search went easier on the AI's program than on C\*. We also asked two AI agents, one for the AI's program and one for C\*, each with full access to its target's code, to build an attacker: they left the AI's program **1.33** and C\* **3.23**. Both also earned more for themselves than the search's best attacker did, so the search's attackers are not the strongest possible against either program. That is one attacker per program, of unequal effort and with no measure of uncertainty, so it is a hint.

The last test plays each program for 200 games against a simple opponent that holds out, then makes one take-it-or-leave-it offer at one of eight distances from the program's last offer. The check that this opponent learns which offer works failed before the experiment began, so our plan fixed its name as "payoff against a uniform mix of 5 tactics" (a name, not a description), and it is the weakest-powered of our measures. Here the AI's program earns **4.97** per game and C\* only **0.18** (the AI's program earns 4.37 as a buyer and 5.58 as a seller; C\* earns 0.31 and 0.05). Several programs got identical scores (the AI's program and the theory-based "last-offer" program both got 4.97), which we report without explaining. Because this picture differs from the near tie above, we do not draw a conclusion from it beyond that the two measures disagree.

One honest limit is clear whatever the rest shows. The AI side is **one** run: if we repeated the whole discovery, we might get a different winner. We can measure the automated search's variation across five starts, but not the AI's. So the answer is a careful case study, not a law about AI.

## What the answer can and cannot tell you

- **It can tell you** whether, in this game, with these opponents, the program the AI agents picked did better for its user than the best program built another way, and by how much, with uncertainty measured across the *test opponents* (not just across repeated games).
- **It cannot tell you** how such programs would fare with real people, with real money, with talk instead of numbers, or over repeated dealings. The human-like opponents are models fitted to role-play chats. The game has only one price and no chat. The smaller AI model wrote some of the opponents. The exploit-building tools are fixed-effort searches, so the exploitability we report is an estimate from attackers of fixed effort, not a guaranteed floor: a cleverer attacker might do more damage, though because attackers chase their own gain it could also do less.
- **It does not claim** to have invented the idea of AI writing and competing strategy code. Other groups have done this in other games. Our claim, from our own literature searches and open to re-checking, is narrower: this exact combination, applied to private-value price haggling, with a locked winner tested once against unseen opponents under a plan fixed in advance, exploit tests after the lock, and a matched automated-search comparison.

## Where to read more

The full paper (`report/report.pdf`) gives the exact rules, every deviation from the plan, and every number with the file it came from.
