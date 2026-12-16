#!/usr/bin/env bash
# Close league generation G: eligibility check, close with the sealed seed, sync the six clones, then the
# fresh-attacker table for every main entry (protocol v2, Deviation 1). Usage: iter2_close_gen.sh G
set -euo pipefail
G="$1"; GG=$(printf "%02d" "$G")
cd "$(dirname "$0")/../.."
export PYTHONPATH=src
LOG=.coordinator/league_close_g${G}.log
if [ ! -f "iter2/league/gen_${GG}/close/results.json" ]; then
  python -m negotiation.league --root iter2/league check --gen "$G" --processes 2 >"$LOG" 2>&1
  python -m negotiation.league --root iter2/league close --gen "$G" --seeds-file .sealed/iter2/seeds.json --processes 2 >>"$LOG" 2>&1
fi
for a in a1 a2 a3 a4 a5 a6; do python scripts/coordinator/iter2_make_clone.py sync "$a" "$G" >>"$LOG" 2>&1; done
if [ ! -f "iter2/league/gen_${GG}/close/odev_all.json" ]; then
  python scripts/coordinator/iter2_odev_all.py --gen "$G" --seeds-file .sealed/iter2/seeds.json --processes 2 >>"$LOG" 2>&1
fi
head -22 "iter2/league/gen_${GG}/close/leaderboard.md"
cat "iter2/league/gen_${GG}/close/odev_all.md" | tail -14
