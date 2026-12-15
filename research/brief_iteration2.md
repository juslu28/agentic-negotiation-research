# Brief for iteration 2 (the final iteration)

The owner's feedback on iteration 1 (2026-12-15), their answers to the coordinator's questions, and the
deadline. This file and `research/brief.md` are the owner's instructions. Where they conflict, this file wins.

**Deadline.** Everything must be finished by **2026-12-18 18:15 UTC** (1:15 pm EST), about 12 hours before the
2026-12-19 06:00 UTC due date, so that the owner has time to check it. The owner paused the work on
2026-12-15 from 19:14 to 23:30 UTC (6:30 pm EST) to save usage, and moved the original 14:00 UTC finish back
by the length of the pause. This is the final iteration.

**Spirit.** "Simple problem, deep efficient research." Study one simple bargaining game thoroughly before any
more complex or realistic version. Say so if the research should be simplified further.

## The game
- **Values.** Draw two values at random and give the higher one to the buyer, so a deal is always possible.
  Future direction: how efficiently a strategy discovers that a deal will not work out.
- **Rounds.** At most 5 rounds, where a round means each person names a price once.
- **No breakdown risk.** Do not analyze breakdown risk. Breakdown risk and risk resilience are future
  directions.

## Scores and metrics
- Use a more intuitive scale than raw price points: the share of the pie.
- Rank strategies on two measures:
  1. surplus;
  2. exploitability.
- Ease of execution is also analyzed. If an AI strategy adds less than 10% surplus over a simple strategy,
  all else equal, the simple strategy should be used in practice, and the AI strategy only online or for very
  important deals.

## Discovery by AI agents
- Agents interact more and compete more:
  - explore and exploit;
  - learn from each other;
  - use any design philosophy.
- Give them a good amount of time.
- **Open code is fine as long as the agents do not all converge to the same strategy.** Prevent this with
  regularization of some agents, a separate held-out agent training process, or another way from the
  literature.
- Provide statistics on the agents' growth as they learn, including surplus and exploitability. Use them to
  check that the agents really learn and do not keep losing to the same tailored attackers.

## Opponents
- Randomize which opponents are held out behind the firewall.
- Include the simple opponent that holds out and then makes a take-it-or-leave-it offer, which did very well
  against C\*, plus other simple but exploitative strategies, as contenders and as training and test opponents.
- Note the opponents that many strategies struggle against.

## Analyses to provide
- **Names:** plain names for every strategy, alongside code names, and a place to learn each strategy.
- **Ease of execution:** an analysis of how hard each strategy is to carry out (see the 10% rule above).
- **Variation by opponent group:** why AI performance varied so much between human-calibrated opponents, AI
  authors and re-implemented published agents. Is the variation bad, and is it related to exploitability?
- **Future direction:** exploitability by an agent given the program's code.

## Website (HaggleLab)
- **The tool is the main part:** a user inputs their haggling situation and priorities and gets a strategy.
- **Result page:**
  - what the strategy is and the reasoning behind it;
  - which strategies it is weak to, and how to handle them;
  - how to execute it;
  - a simulator to practice it against common and advanced haggling strategies and scenarios, without so
    many that they become hard to search through.
- **Main page:** under the tool, a brief plain-language summary of the deliverable, its use cases, the
  motivation and the results.
- **Language:** everything on the main and result pages is in plain terms.
- **Look:** a fun, good-looking site, inspired by Spliddit.
- **The research:** a header link leads to the research and all its details, kept separate.
- The coordinator chooses the best design for the tool and the whole site.

## Working style
- Read the work as a professor would and choose the best actions.
- Send concise but detailed progress reports about every 5 hours, and no frequent small updates.
- Be thorough but efficient, and run work in parallel where possible.
- Address as many of the iteration-1 limitations as possible.
