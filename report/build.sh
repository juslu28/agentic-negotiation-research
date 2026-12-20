#!/usr/bin/env bash
# Build report.pdf and overview.pdf: pandoc -> HTML (print CSS) -> Chromium PDF via Playwright.
# Usage: bash report/build.sh   (run from anywhere; needs pandoc, matplotlib, Node playwright, Chromium)
set -euo pipefail
cd "$(dirname "$0")"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-/opt/pw-browsers}"
export NODE_PATH="${NODE_PATH:-/opt/node22/lib/node_modules}"

# 1. figures, from committed files only
(cd .. && PYTHONPATH=src nice -n 10 python report/make_figures.py)

# 2. markdown -> HTML; placeholders [[RESULT: ...]] are highlighted
render() {  # $1 = base name, rest = extra pandoc args
  local name="$1"; shift
  pandoc "$name.md" --from markdown+smart --standalone --embed-resources --citeproc \
    --css style.css --metadata lang=en "$@" -o "$name.html"
  python - "$name.html" <<'EOF'
import re, sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
s = re.sub(r"\[\[RESULT:(.*?)\]\]", lambda m: '<span class="ph">[[RESULT:%s]]</span>' % m.group(1), s, flags=re.S)
open(p, "w", encoding="utf-8").write(s)
EOF
}
render report
render overview --css overview.css

# 3. HTML -> PDF
node print_pdf.mjs report.html report.pdf
node print_pdf.mjs overview.html overview.pdf
echo "built report/report.pdf and report/overview.pdf"
