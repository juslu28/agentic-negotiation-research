# Agentic Negotiation Research

**Can AI agents design better haggling strategies than the methods we already have?**
A controlled experiment, a research paper, and a free tool built from the results.

**Result:** the AI-designed strategy did not beat the computer-tuned one. It kept 46.7% of the available gain
against unseen test opponents; the computer-tuned strategy kept 53.5%.

| Start here | |
|---|---|
| **Try the tool** | [HaggleLab: get a haggling game plan](https://agentic-negotiation-research-app.vercel.app/) |
| **Read the paper** | [Online](https://agentic-negotiation-research-app.vercel.app/paper) · [PDF](paper/paper.pdf) (27 pages) |
| **Short on time?** | Plain-language overview: [online](https://agentic-negotiation-research-app.vercel.app/overview) · [PDF](paper/overview.pdf) (5 pages) |
| **Strategies** | [Every strategy explained, for buyers and for sellers](report/strategies_v2.md) |

[![HaggleLab home page](docs/images/hagglelab-home.png)](https://agentic-negotiation-research-app.vercel.app/)

## The question

Software that negotiates a price on someone's behalf needs a strategy. This project asks whether AI agents,
competing against each other to write haggling strategies as code, come up with something better than the
conventional toolkit: textbook bargaining theory, published negotiation programs, common tactics, and a
computer tuning the numbers of a fixed strategy template by trial and error.

What counts as "better" was decided before seeing the results. Each side chose its candidate by an equal mix
of two measures, and the main test compares the first of them:

- **Share of the pie.** How much of the available gain a strategy keeps on average, against opponents that no
  strategy designer had seen. A haggle that ends without a deal counts as zero for both sides.
- **Worst case.** How much it still keeps against an opponent built specifically to beat it.

A third consideration is ease of use: a strategy a person can follow from a one-page cheat sheet is preferred
unless a harder one earns at least 10% more.

## The experiment

- **The game.** A buyer and a seller each know only their own walk-away price. They take turns naming prices for
  at most five rounds: the seller names the first price, the buyer the last. A deal is always possible, so
  every failed haggle leaves gains on the table.
- **The AI side.** Six AI agents (instances of one language model, Claude Fable 5.2 by Anthropic) in two
  teams wrote strategies as code over three design cycles. They could study each other's entries within a
  team and submit attackers against the leaders.
- **The conventional side.** Four strategies from bargaining theory, published negotiation programs, common
  tactics, a search over short memorizable rules, and computer tuning of a 26-number strategy template.
- **The test.** Each side picked one strategy using the same rule. Both were locked, with file fingerprints
  recorded, and then tested once against 124 test opponents in four groups that neither side had seen during
  design: common tactics with fresh settings, published programs, strategies written by separate AI agents
  that never saw the competition, and computer models calibrated on human bargaining chats (models, not real
  people). Two of the groups are fresh versions of familiar types; two are entirely new designs.
- **Safeguards.** The plan was written and fixed before any strategy was designed. The final test was run a
  single time, and the code refuses to run it again. Uncertainty is reported across opponents, not only
  across simulated games.

## What we found

**The AI-designed strategy did not win.** In the final test it kept 46.7% of the pie and the computer-tuned
strategy kept 53.5%: a difference of 6.8 percentage points (95% confidence interval 5.3 to 8.4).

| | AI-designed pick (Open Floor) | Computer-tuned pick |
|---|---|---|
| Share of the pie against unseen opponents | 46.7% | **53.5%** |
| Worst-case share, against an attacker found by computer | 44.9% | **51.2%** |
| Worst-case share, against an attacker that can read the strategy's code | **47.1%** | 35.3% |

- **Buying or selling.** Each strategy plays both roles equally, and the 6.8 points is the average of the two:
  the gap was 13.3 points when selling and 0.3 when buying. In a simulation made after the results were in,
  the computer-tuned strategy, as seller, accepts a modest final bid, while the AI-designed one holds out for
  more and loses those deals.
- **Which opponents.** The gap was largest against the computer models calibrated on human bargaining chats
  (16.4 points). Leaving that group out, the AI-designed pick still kept less (3.6 points, 95% confidence
  interval 1.6 to 5.7).
- **The AI agents' pick was their weakest entry.** All seven other AI-designed finalists scored higher on the
  test opponents than Open Floor, though each still scored below the computer-tuned pick. Against an attacker
  that can read the strategy's code, every AI-designed finalist kept more (46% to 48%) than every
  computer-tuned strategy (35% to 42%). That last comparison is descriptive: one attacker design and no
  confidence interval.
- **For a person, a simpler strategy is enough.** The best strategy needs a computer and earns 7.5% more than
  Signal Floor, an AI-designed strategy that fits on a one-page cheat sheet. Under the 10% rule, Signal Floor
  is the one to use by hand, although the interval (4.4% to 10.9%) does not rule out a gap slightly above 10%.
  This comparison was made after the results were in. HaggleLab applies the same rule separately for buyers
  and sellers, so it may recommend a different strategy for your side.

![Each finalist's share of the pie against its worst-case share](app/img/research/final_frontier.png)

### What limits the conclusion

- It is one short competition: three design cycles of 7 to 17 minutes each, out of up to eight planned. Both
  sides stopped after the same three cycles.
- The computer-tuning side tried far more candidates (about nine times the practice games) and kept the best
  of five runs. The AI agents never saw the tuned strategies.
- The game is deliberately simple: one price, five rounds, simulated opponents. Nothing here was tested on
  people.

The result says that AI design did not beat computer tuning in this setup. It does not say AI agents cannot.
The most promising next step is to let the agents see the tuned strategies and use the tuning tool
themselves.

## HaggleLab, the tool

[HaggleLab](https://agentic-negotiation-research-app.vercel.app/) turns the results into something usable.
Say whether you are buying or selling, your walk-away price and the likely price range, and it returns:

- a five-round plan in your own numbers: what to offer each round and when to say yes;
- why the plan works and why it was recommended over the others;
- where the strategy came from (an AI agent in this study, a published program, textbook theory, computer
  tuning) and the closest published ideas;
- what beats it, and a simulator to practice against bots.

It runs entirely in the browser. Nothing you type leaves your device.

[![A HaggleLab plan for a buyer](docs/images/hagglelab-plan.png)](https://agentic-negotiation-research-app.vercel.app/)

## Read more

| Document | What it is |
|---|---|
| [Research paper](paper/paper.pdf) ([online](https://agentic-negotiation-research-app.vercel.app/paper), [source](report/report_v2.md)) | Background, design, all results, discussion, limitations, deviations from the plan |
| [Overview](paper/overview.pdf) ([online](https://agentic-negotiation-research-app.vercel.app/overview), [source](report/overview_v2.md)) | The study in plain language, with two cheat sheets |
| [Strategy guide](report/strategies_v2.md) | All 26 finalists: the idea, the steps for each role, the reasoning, the origin |
| [Protocol](research/protocol_v2.md) | The plan fixed before any strategy was designed, and every later deviation |
| [Final test summary](iter2/final2/summary.md) | The stored output of the one-time final test |
| [Results analysis](iter2/analysis/final_report.md) | Tables and figures behind the paper, including the analyses made after the fact |
| [Origin check](research/audits/iter2_provenance_check.md) | How the AI-designed strategies compare with published tactics |

### The first iteration

An earlier iteration studied a longer game with a risk that talks break down. There, the AI-designed strategy
earned 0.65 price points per game more than the conventional pick (95% confidence interval 0.19 to 1.10).
That pick turned out to be the weakest of five computer-tuning runs; against the other four the lead was
about a quarter of a point, with an interval reaching zero. Its
[paper](report/report.pdf), [overview](report/overview.pdf) and
[interactive explorer](https://agentic-negotiation-research-app.vercel.app/research/) remain available. The
second iteration simplified the game and tightened the comparison; the two results are compared in the
paper's appendix.

## Repository guide

| Path | Contents |
|---|---|
| `paper/` | The research paper and the overview as PDFs |
| `app/` | The HaggleLab website (static HTML, CSS and JavaScript) |
| `report/` | Sources of the papers and overviews, figures, the strategy guide, the first iteration's PDFs ([index](report/README.md)) |
| `research/` | Protocols, literature and theory, audits, and the working logs ([index](research/README.md)) |
| `src/negotiation/` | The game engine, strategies, opponent pools, tuning and evaluation code |
| `iter2/` | The second iteration's record: opponent pools, the AI competition, tuning runs, frozen strategies, final test results, analysis ([index](iter2/README.md)) |
| `final/`, `freeze/`, `heldout/`, `selection/`, `control/`, `arena/`, `tuning/`, `t9/` | The first iteration's record (`t9/`: AI challengers attacking the frozen strategies, added after the freeze) |
| `data/` | Checksums, data split and model fits for the human bargaining data (the raw data is not included) |
| `scripts/`, `tests/` | Command-line tools and the test suite |
| `docs/` | Game rules, evaluation procedures, screenshots and the [developer guide](docs/DEVELOPMENT.md) |
| `pyproject.toml`, `requirements*.txt` | Package metadata and dependencies (`requirements-lock.txt`: exact versions used for the final runs) |
| `vercel.json` | Website hosting configuration (a copy is kept in `app/`) |
| `CLAUDE.md`, `.claude/` | Standing instructions and tool permissions given to the AI agents (kept for transparency) |
| `CITATION.cff` | Citation metadata |
| `LICENSE`, `LICENSE-CC-BY-4.0.txt` | Licenses (see [License](#license)) |

## Reproduce and verify

Python 3.11 or later.

```bash
pip install -r requirements.txt && pip install -e .
```

Check that the stored results match the frozen strategies and seeds:

```bash
python scripts/final2.py verify --seeds iter2/freeze/seeds_revealed.json
```

Rebuild the analysis tables and figures from the stored results (about a minute; it rewrites the committed
copies in `iter2/analysis/` and `report/figures/v2/`):

```bash
PYTHONPATH=src python scripts/iter2/final_analysis.py
```

Run the website locally:

```bash
python -m http.server -d app 8000
```

The final test itself was run once by design and cannot be re-run. Setup details, every command and the
package layout are in the [developer guide](docs/DEVELOPMENT.md).

## How this project was made

The experiments, analysis, writing and website were produced by AI agents (Claude models, Anthropic) working
under the direction and review of Justin Lu. The paper's section "Author contributions and use of AI" says who
did what. The safeguards above (a fixed plan, frozen strategies, a single final test,
separation between strategy designers and test opponents, and fact-checks of the reported numbers by
separate agents, recorded in `research/audits/` for the paper's version of 16 December 2026; the later rewrite
changed no number) exist so that the results can be checked regardless of who
or what produced them. Everything needed to check them is in this repository.

## Citing

> Lu, J. (2026). *AI-Designed Bargaining Strategies Did Not Outperform a Tuned
> Conventional Baseline: A Pre-Specified Held-Out Evaluation in a Five-Round Price Negotiation.*
> https://github.com/juslu28/agentic-negotiation-research

## License

- **Code and all other files not listed below:** [MIT License](LICENSE).
- **Text and figures** (the papers, overviews and strategy guide in `paper/` and `report/`, the Markdown
  documents in `research/` and `docs/`, all figures and screenshots, including their copies in `app/img/` and
  `docs/images/`, and the website's text): [Creative Commons Attribution 4.0](LICENSE-CC-BY-4.0.txt). Please
  cite the paper as shown above. Scripts and stylesheets in those folders are code (MIT).
- **Font:** `app/fonts/nunito-latin-wght-normal.woff2` is Nunito (Copyright 2014 The Nunito Project Authors),
  used under the SIL Open Font License 1.1; see `app/fonts/OFL-Nunito.txt`.
- **Third-party data, not included:** the human bargaining data, CraigslistBargain (He, Chen, Balakrishnan
  and Liang, 2018), has no stated license and is not in this repository. The repository holds only material
  derived from it: checksums, post IDs and the data split (`data/checksums/`, `data/splits/`), aggregate
  statistics (`data/aggregates/`) and fitted model parameters (`data/models/`, `heldout/H_R/`,
  `heldout/sealed/human_k/profiles/`, `app/data/hagglelab.json`). No dialogue or listing text is included.
  These derived files are released under the MIT License to the extent of the author's rights; please also
  cite the dataset.
- **Published negotiation programs:** the versions in `src/negotiation/literature/` and in the held-out pools
  are re-implementations written for this project's single-price game from the published descriptions of the
  mechanisms. No third-party source files are included.
