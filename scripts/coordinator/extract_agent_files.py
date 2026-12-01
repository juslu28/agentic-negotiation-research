"""Write the <<<FILE path>>> ... <<<END FILE>>> blocks of an agent's last reply into a worktree.

    python extract_files.py AGENT_OUTPUT_JSONL WORKTREE [--only path,...]

The coordinator writes the deliverable files that the harness refuses to let subagents write.
Prints each path written with its size; refuses paths outside the worktree.
"""
import json
import re
import sys
from pathlib import Path

out, wt = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
only = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
texts = []
for ln in out.open():
    try:
        r = json.loads(ln)
    except Exception:
        continue
    if r.get("type") == "assistant":
        t = "".join(c.get("text", "") for c in r.get("message", {}).get("content", []) if c.get("type") == "text")
        if "<<<FILE " in t:
            texts.append(t)
if not texts:
    sys.exit("no wrapped files found in the agent's replies")
blob = texts[-1]
n = 0
for m in re.finditer(r"<<<FILE ([^>\n]+)>>>\n(.*?)\n?<<<END FILE>>>", blob, re.S):
    rel, body = m.group(1).strip(), m.group(2)
    if only and rel not in only:
        continue
    dst = (wt / rel).resolve()
    if wt not in dst.parents:
        sys.exit(f"refusing path outside the worktree: {rel}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(body.rstrip("\n") + "\n")
    n += 1
    print(f"wrote {dst} ({len(body.split())} words)")
if not n:
    sys.exit("markers found but no complete <<<FILE>>> ... <<<END FILE>>> block")
