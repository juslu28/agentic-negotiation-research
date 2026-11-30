"""Coordinator-only: render the T2 notice ("results ready, next generation open") after a close.

    python scripts/coordinator/render_t2.py --gen G --reason "all four workers submitted" --close "2026-11-30 01:10"

Writes .coordinator/T2_gen_GG.txt (one message for all four workers), appends it
verbatim to research/discovery_messages.md, and records the next generation's open
time and close deadline in .coordinator/agents.json. The coordinator then sends
the file's text unchanged to w1-w4 with SendMessage.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / ".published" / "arena" / "ai"
COORD = ROOT / ".coordinator"
LOG = ROOT / "research" / "discovery_messages.md"

T2 = ("Generation {G} has closed ({REASON}). Its results are in {PUBLISHED}/arena/ai/gen_{GG}/: results.json, "
      "leaderboard.md, traces.json and peers.json (the black-box peer registry for your harness). The current "
      "leader is {LEADER_NAME} (author {LEADER_AUTHOR}). The challenger results are in the same folder.\n\n"
      "Generation {G1} is open now. It closes when all four workers have submitted, or at {CLOSE_TIME} UTC, "
      "whichever comes first. Submit by committing submissions/gen_{GG1}.json. When you have submitted, end your "
      "turn with a short status report (at most 150 words).\n\n"
      # Deviation 3 (protocol section 13), from generation 1 on.
      "Keep every file you create, including temporary scripts and outputs, inside your own working directory "
      "(for example in a tmp/ folder there); do not use the session's shared scratch directory.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", type=int, required=True)
    ap.add_argument("--reason", required=True)
    ap.add_argument("--close", required=True, help="close deadline, 'YYYY-MM-DD HH:MM' (UTC)")
    a = ap.parse_args()
    g = a.gen
    lr_path = PUB / f"gen_{g:02d}" / "leader_rescore.json"    # protocol 6.5 leader (Deviation 4)
    if lr_path.exists():
        leader = json.loads(lr_path.read_text())["leader"]
    else:
        leader = json.loads((PUB / f"gen_{g:02d}" / "results.json").read_text())["leader"]
    name = leader["name"]
    author = leader.get("author") or name.split(":")[0]
    msg = T2.format(G=g, GG=f"{g:02d}", REASON=a.reason, PUBLISHED=str(ROOT / ".published"),
                    LEADER_NAME=name, LEADER_AUTHOR=author, G1=g + 1, GG1=f"{g + 1:02d}", CLOSE_TIME=a.close)
    out = COORD / f"T2_gen_{g:02d}.txt"
    if out.exists():
        raise SystemExit(f"{out} exists; T2 for generation {g} was already rendered")
    out.write_text(msg)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    with LOG.open("a") as fh:
        fh.write(f"\n## {now} — T2 to w1, w2, w3, w4 (generation {g:02d} closed; generation {g + 1:02d} open)\n\n")
        fh.write("\n".join("> " + ln if ln else ">" for ln in msg.split("\n")) + "\n")
    agents_p = COORD / "agents.json"
    agents = json.loads(agents_p.read_text())
    agents.setdefault("generation_open", {})[str(g + 1)] = now
    agents.setdefault("generation_close_deadline", {})[str(g + 1)] = f"{a.close} UTC"
    agents_p.write_text(json.dumps(agents, indent=1) + "\n")
    print(msg)


if __name__ == "__main__":
    main()
