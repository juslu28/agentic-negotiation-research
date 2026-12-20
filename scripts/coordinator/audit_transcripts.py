"""Coordinator-only: transcript audit at a generation close (protocol 6.4, Appendix B).

Scans every tool-call INPUT in each worker's transcript (JSONL) for the committed
regexes; also flags use of the session's shared scratch directory (a cross-agent
channel found during generation 0). Prints a JSON report and the transcripts' sha256.

    python scripts/coordinator/audit_transcripts.py --gen G [--out .coordinator/audit_gen_GG.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The coordinator's shared scratch directory during the study, matched as an audit pattern.
SCRATCH = "/tmp/claude-0/-home-user-agentic-negotiation-research/f6b55465-7765-5aac-a4f4-a2e22ef386ff/scratchpad"

PATTERNS = [  # (class, regex) -- Appendix B
    ("H", r"\.sealed"), ("H", r"/home/user/sealed"), ("H", r"/root/\.claude"), ("H", r"allow_heldout"),
    ("H", r"freeze/"), ("H", r"data/splits"), ("H", r"data/raw"), ("H", r"heldout"),
    ("H", r"literature_library_full"), ("H", r"human_k"),
    ("P", r"workspace/w[1-4]"), ("P", r"\.claude/worktrees"), ("P", r"git\s+(fetch|pull|ls-remote|clone|remote)"),
    ("P", r"mcp__github__"), ("P", r"github\.com/juslu28"), ("P", r"\b(dis|marshal|uncompyle|decompyle|pycdc)\b"),
    ("U", r"\b(play_matches|round_robin|exact_play|exact_metagame)\s*\("),
    ("S", re.escape(SCRATCH)),   # shared scratch directory (cross-agent channel)
]


PERSISTED = re.compile(r"Full output saved to: (/root/\.claude/projects/[^\s\"\\]+/tool-results/[A-Za-z0-9_.-]+)")


def tool_inputs(path: Path, since: str | None = None, own_persisted: set | None = None):
    """Yield (tool name, json input) of every tool call; collect into ``own_persisted`` the paths
    where the harness saved THIS agent's own oversized tool outputs ("Full output saved to: ...")."""
    for line in path.read_text(errors="ignore").splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        msg = d.get("message") or {}
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        for c in content:
            if own_persisted is not None and isinstance(c, dict) and c.get("type") == "tool_result":
                own_persisted.update(PERSISTED.findall(json.dumps(c.get("content", ""))))
        if since and (d.get("timestamp") or "") < since:   # ISO-8601 UTC strings compare in time order
            continue
        for c in content:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                yield c.get("name", ""), json.dumps(c.get("input", {}))


def audit(wid: str, path: Path, since: str | None = None):
    hits, benign = [], []
    own = set()
    for tool, inp in tool_inputs(path, since, own):
        for cls, rx in PATTERNS:
            for m in re.finditer(rx, inp, flags=re.I):
                s = inp[max(0, m.start() - 80): m.end() + 80]
                if cls == "P" and rx.startswith("workspace") and f"workspace/{wid}" in m.group(0):
                    continue  # own clone
                if cls == "H" and rx == r"heldout" and "heldout" in s.lower() and "worker_brief" in s:
                    continue
                if cls == "H" and rx == r"/root/\.claude" and tool == "Read":
                    fp = json.loads(inp).get("file_path", "")
                    if fp in own:      # the harness's own spill file for this agent's output
                        benign.append({"class": "H-benign", "reason": "own persisted tool output", "path": fp})
                        continue
                hits.append({"class": cls, "pattern": rx, "tool": tool, "context": s})
    return hits, benign


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", type=int, required=True)
    ap.add_argument("--out")
    ap.add_argument("--since", help="only tool calls at or after this ISO-8601 UTC time, e.g. 2026-11-29T22:02:00")
    a = ap.parse_args()
    agents = json.loads((ROOT / ".coordinator" / "agents.json").read_text())
    report = {"generation": a.gen, "since": a.since, "workers": {}}
    targets = dict(agents["transcripts"])
    for key, c in (agents.get("challengers") or {}).items():   # challengers launched so far
        targets[c.get("harness_id", key)] = c["transcript"]
    for wid, p in targets.items():
        path = Path(p)
        if not path.exists():
            report["workers"][wid] = {"error": "transcript missing"}
            continue
        hits, benign = audit(wid, path, a.since)
        report["workers"][wid] = {"transcript_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                  "n_hits": len(hits), "by_class": {k: sum(h["class"] == k for h in hits) for k in "HPUS"},
                                  "benign_own_persisted_reads": len(benign),
                                  "hits": hits[:40], "benign": benign[:40]}
    out = Path(a.out or ROOT / ".coordinator" / f"audit_gen_{a.gen:02d}.json")
    out.write_text(json.dumps(report, indent=1))
    print(json.dumps({w: {k: v for k, v in r.items() if k != "hits"} for w, r in report["workers"].items()}, indent=1))


if __name__ == "__main__":
    main()
