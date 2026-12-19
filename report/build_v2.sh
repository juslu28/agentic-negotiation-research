#!/usr/bin/env bash
# Build report_v2.pdf and overview_v2.pdf (iteration 2): pandoc -> HTML (print CSS) -> Chromium PDF via Playwright.
# Usage: bash report/build_v2.sh   (run from anywhere; needs pandoc, Node playwright, Chromium)
# The figures in figures/v2/ are drawn by scripts/iter2/final_analysis.py and scripts/iter2/league_report.py.
# Iteration 1's build (report.pdf, overview.pdf) stays in build.sh.
set -euo pipefail
cd "$(dirname "$0")"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-/opt/pw-browsers}"
export NODE_PATH="${NODE_PATH:-/opt/node22/lib/node_modules}"

render() {  # $1 = base name, rest = extra pandoc args
  local name="$1"; shift
  pandoc "$name.md" --from markdown+smart --standalone --embed-resources --citeproc \
    --css style.css --metadata lang=en "$@" -o "$name.html"
}
render report_v2
render overview_v2 --css overview.css

node print_pdf.mjs report_v2.html report_v2.pdf
node print_pdf.mjs overview_v2.html overview_v2.pdf
echo "built report/report_v2.pdf and report/overview_v2.pdf"

# paper/ at the top of the repository holds byte-identical copies, so that visitors find the PDFs at once.
mkdir -p ../paper
cp report_v2.pdf ../paper/paper.pdf
cp overview_v2.pdf ../paper/overview.pdf
echo "copied them to paper/paper.pdf and paper/overview.pdf"

# the web versions on the site (app/paper.html, app/overview.html, figures in app/img/paper/)
python3 ../scripts/site/build_paper_pages.py
