# The paper

**AI-Designed Bargaining Strategies Did Not Outperform a Tuned Conventional Baseline: A Pre-Specified Held-Out
Evaluation in a Five-Round Price Negotiation**

Justin Lu, December 2026

| Read | PDF | Online |
|---|---|---|
| The full paper | [paper.pdf](paper.pdf) | [agentic-negotiation-research-app.vercel.app/paper](https://agentic-negotiation-research-app.vercel.app/paper) |
| A short, plain-language overview | [overview.pdf](overview.pdf) | [agentic-negotiation-research-app.vercel.app/overview](https://agentic-negotiation-research-app.vercel.app/overview) |

## Summary

This paper reports a pre-specified, once-only held-out evaluation in a five-round bilateral price negotiation with
private values in which a deal is always possible. Six AI agents, working in two teams of three, wrote strategies as
code in an open league over three design cycles (generations). The conventional arm comprised CMA-ES tuning of a
26-parameter strategy family (five seeds, each matched to the league's game spend per generation), a three-parameter
rule search, four theory-derived strategies, published negotiation agents and common tactics. The league's selection
earned 46.7% of the expected gains from trade, averaged over all games including those that ended without
agreement, and the conventional selection, a CMA-ES-tuned strategy, 53.5% (difference −6.81 percentage points; 95%
confidence interval −8.35 to −5.26, clustered by opponent), so the league's selection was worse under the
pre-specified rule. The gap arose almost entirely in the seller role and was largest against synthetic,
human-calibrated opponent models. The evidence concerns AI design in place of, not in addition to, parameter tuning,
in one short league run.

## Other versions and related documents

- Markdown sources: [report_v2.md](../report/report_v2.md) (the paper) and
  [overview_v2.md](../report/overview_v2.md) (the overview), in [`report/`](../report/).
- Strategy guide, every finalist strategy with cheat sheets: [strategies_v2.md](../report/strategies_v2.md).
- The project's first iteration: [report.pdf](../report/report.pdf) and [overview.pdf](../report/overview.pdf).

The two PDFs in this folder are copies of `report/report_v2.pdf` and `report/overview_v2.pdf`, produced by
`report/build_v2.sh`.

The paper and the overview are licensed under [Creative Commons Attribution 4.0](../LICENSE-CC-BY-4.0.txt).
