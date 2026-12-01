---
title: "Can an AI Invent a Better Haggler? A Plain-Language Overview"
subtitle: "Agentic Negotiation Research (draft: the final answer is still pending)"
date: "Draft of 2026-12-01"
---

::: {.callout}
**In one paragraph.** We asked whether AI "research agents" can invent haggling programs that win more for the person they work for than the best programs that automated search or textbook theory can produce, even against opponents the inventors never met, and whether a program that wins can still be tricked. On the data the inventors could study, the AI's best program did win. The real test is against opponents they could not study. `[[RESULT: one plain sentence with the final answer, from final/results.json headline]]`
:::

## What we asked

Imagine you hand a program the job of haggling for you: buying a used bike, or selling a sofa. The program talks to another program that is haggling for someone else. Who writes such a program? Increasingly, the answer is another AI.

So the question is this. If AI research agents (AI systems that write and improve code on their own) compete to invent the best haggling program, is the winner better for its user than the best program we could get without AI inventors? "Better" means it earns its user more *surplus*, which is the gap between the price you pay or receive and the most you would have paid or the least you would have accepted. We count surplus in "price points", the game's own units. No real money is involved anywhere in this study.

There is a second half to the question. Suppose someone builds a program specifically to take advantage of your delegate. How much of the surplus survives? We call a delegate *exploitable* when a challenger who has studied it can make it earn noticeably less.

## Why it matters

Programs that negotiate for people are arriving. Whether they serve their users well matters in three ways.

- **Fair comparison.** It is easy to claim "AI found a clever strategy" after testing only against opponents it was trained on. A strategy can look brilliant simply because it memorized its practice partners.
- **Safety from being exploited.** A delegate that is easy to trick costs its user money in the real world. A delegate that never makes a deal is impossible to trick, yet it is useless. So we always report how much a delegate earns *and* how easily it is exploited, never one without the other.
- **A sober baseline.** Automated search, which tries thousands of variations and keeps the best, is cheap and strong. If the AI inventors only match it, that is worth knowing.

## How the experiment was set up

**The game.** One buyer and one seller haggle over a single item. Each has a private number: what the item is worth to the buyer, and what it costs the seller. They take turns making offers, up to 20 offers. After each rejection there is a 5% chance the talks collapse, so dragging things out has a price. The programs may not look at the other side's private number, only at the offers made so far. Each program plays both the buyer and the seller, because going first or last is an advantage and we do not want that to decide the winner.

**The AI side.** Four AI research agents each received a different design philosophy: one based on game theory, one on learning about the opponent, one on evolution-style learning, and one on probing the opponent with test offers. Over five rounds ("generations") they wrote programs, played them against many practice opponents, saw the results, and improved. At the end of each round, an automated challenger tried to exploit the current leader.

**The non-AI side.** We gave a matched amount of computer effort to an automated search that tweaks the settings of a 26-knob program family, repeated with five different random starts. We also included carefully tuned simple strategies, strategies derived from bargaining theory, and published negotiation programs from the research literature. The best of all of these is the "strongest non-AI comparator".

**The practice opponents.** The AI agents trained against 46 practice opponents: classic strategies, theory-based programs, published agents and "human-calibrated" opponents. Be careful with that last term. These opponents are *not people*. They are programs whose behavior is fitted to a public collection of 6,682 role-play haggling chats (called CraigslistBargain). They are stand-ins for human haggling, and the fitting involves assumptions we disclose in the paper.

**The firewall.** This is the most important design feature. The AI agents were never allowed to see the final test opponents, or the data those opponents are built from. Their work happened in isolated folders, every action they took was scanned afterwards for any attempt to look, and the scans found nothing. Each run of the game was recorded in a ledger with a fixed budget, so nobody could quietly use extra practice.

**Why unseen opponents matter.** A student who memorizes last year's exam may ace it and then fail a new one. Our AI agents could study 46 practice opponents in detail, and the best AI program turns out to contain much of that knowledge: it recognizes many of those opponents by their first offers and responds in a way tuned to each. That is allowed, and it is clever, but it might not carry over. So we built a second, separate set of test opponents that does not exist until the winners are locked:

- twelve profiles fitted to *different* chats than the practice ones, in three versions (one of them designed by a separate agent and kept sealed);
- forty programs written by ten other AI authors, each with a secret design philosophy, who worked only after the winners were locked and never saw them;
- sixteen programs re-implemented from eight published negotiation designs, which were kept secret until the lock.

**Locking and testing once.** Before the test opponents were created, we "froze" the winners: we recorded a fingerprint (a hash) of every strategy file so nobody could change them afterwards. The final test is run once by a program that refuses to run a second time. Everything not decided in advance is labeled as exploratory. We say "pre-specified", not "pre-registered": the plan was written down and reviewed by independent agents before the experiment started, but it was not filed with an outside registry.

## What happened during discovery

The AI search ran from 29 November 2026 and was cut off on 30 November at a deadline fixed in advance, after five complete generations. It was slowed by usage limits on the AI service, which paused the agents for hours at a time. Because the stop came from the clock and not from the search having settled down, we describe it as "deadline-stopped", not "converged".

- **The leader kept changing.** A program by the game-theory agent led in the first round, the opponent-modeling agent's in the second, and from the third round on the probing agent's programs led. The leader's score on the practice opponents rose only modestly after the first round, from about 7.3 to about 7.7 price points per game.
- **The final AI winner** (called A\*) scored 7.75 on the practice opponents. The strongest non-AI comparator (C\*), a program found by the automated search, scored 6.64. The simple tuned strategies, theory programs and published agents scored lower, between 2.9 and 6.4. These are scores on the practice opponents the AI agents could study, so they are *not* the final answer.
- **The automated search was steady.** Its five random starts all ended within 0.03 points of each other. So the comparison is against a stable baseline, not a lucky one.
- **Exploitation was easy on the practice opponents.** Every round, the automated challenger found a program that cut the leader's surplus from roughly 7.5 to between 2 and 3 points. This is the same kind of warning we expect: a program tuned to its practice partners can be taken apart by an opponent tuned to *it*.

**What went wrong along the way.** We report these in full, because they matter for trust.

- All agents were told to use one shared scratch folder, so two agents' temporary files collided. One agent's script overwrote another's, and one error message named another agent's code. We found it in the first audit, nothing meaningful crossed between them, and we fixed it for every later round.
- Our own scoring code had two bugs, discovered at the first round and fixed: leaders were chosen with too few simulated games, and one automated challenger was dropped by mistake.
- Our exploit-measuring tool crashed on a program that never makes any deal; a five-line fix and a new test solved it.
- Planned AI challengers for rounds 1 to 4 were not completed, because the usage limits left room only for the main agents.
- A group of published agents was left out of the first winner-selection run. We scored them afterwards in exactly the same way. The best of them was well below the automated search's best, so the comparison did not change, but we recorded the correction.
- One of the five automated-search runs was restarted from scratch after a budget-counting error, and reproduced its own first round exactly.
- Late on, an agent building a test opponent accidentally stopped other agents' safety checks by killing processes too broadly. No strategy information changed hands, and the checks are re-run.
- To finish in the time the owner set, the later work (the test-opponent authors, reviewers and these writers) was run on a smaller AI model than the one that did the discovery. The test opponents written by the smaller model may be a little weaker than ones the larger model would write.

## What the final answer is

`[[RESULT: the primary verdict in plain words (the AI winner was clearly better, no meaningfully better, or the data cannot tell), the size of the difference in price points with its uncertainty, from final/results.json headline and primary]]`

`[[RESULT: how it split across the three groups of test opponents (human-profile models, unseen AI-written programs, published agents) and whether it holds on the groups with no known advantage for the AI side, from final/stage4_sensitivity.json per_stratum and delta_clean]]`

`[[RESULT: how easily the AI winner and the non-AI winner were exploited, and how much each kept after the exploit challengers, from final/stage5_oracle.json S_adv and X; plus the separate small add-on with two AI exploit-builders, kept apart from the main numbers]]`

One honest limit is already clear, whatever the answer. The AI side is **one** run: if we repeated the whole discovery, we might get a different winner. We can measure the automated search's variation across five starts, but not the AI's. So the answer is a careful case study, not a law about AI.

## What the answer can and cannot tell you

- **It can tell you** whether, in this game, with these opponents, the program the AI agents picked did better for its user than the best program built another way, and by how much, with uncertainty measured across the *test opponents* (not just across repeated games).
- **It cannot tell you** how such programs would fare with real people, with real money, with talk instead of numbers, or over repeated dealings. The human-like opponents are models fitted to role-play chats. The game has only one price and no chat. The smaller AI model wrote some opponents. The exploit-building tool is a fixed-effort search, so the exploitability we report is a *floor*: a cleverer attacker might do more damage.
- **It does not claim** to have invented the idea of AI writing and competing strategy code. Other groups have done this in other games. Our claim, which comes from our own literature searches and could be checked again, is narrower: this exact combination, applied to private-value price haggling, with a locked winner, unseen opponents and exploit tests.

## Where to read more

The full paper (`report/report.pdf`) gives the exact rules, every deviation from the plan, and every number with the file it came from.
