# Paper sources and figures

The paper and overview PDFs for visitors are in [`paper/`](../paper/README.md). This folder holds their sources
for both iterations of the study. Files with the `_v2` suffix belong to the second iteration, the published study.

| Iteration | Files | Built by |
|---|---|---|
| Second (current) | [report_v2.md](report_v2.md) / `.pdf` (the paper; copy in `paper/paper.pdf`), [overview_v2.md](overview_v2.md) / `.pdf` (copy in `paper/overview.pdf`), [strategies_v2.md](strategies_v2.md) (strategy guide), `figures/v2/` | `bash report/build_v2.sh`; the figures by `scripts/iter2/`, the strategy guide by `scripts/site/build_hagglelab.py` |
| First | [report.md](report.md) / `.pdf`, [overview.md](overview.md) / `.pdf`, [strategies.md](strategies.md), [results_tables.md](results_tables.md), `figures/*.png`, `strategy_descriptions.json` | `bash report/build.sh`, `make_results.py`, `make_figures.py`, `build_strategy_descriptions.py` |

Shared: `style.css` and `overview.css` (print styles) and `print_pdf.mjs` (HTML to PDF with Playwright).
`hagglelab/screenshots/` holds the desktop and mobile screenshots written by the website's smoke test
(`scripts/site/smoke_test.mjs`); the README's screenshots are in `docs/images/`.
