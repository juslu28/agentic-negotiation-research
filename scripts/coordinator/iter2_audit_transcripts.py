"""Coordinator/auditor only: iteration-2 transcript audit (protocol_v2 section 8.2).

Adapts iteration 1's ``audit_transcripts.py`` (whose patterns and agent table were iteration-1 specific) to the
committed iteration-2 regex table ``research/audits/iter2_patterns.json``:

* every tool-call INPUT of each league agent's transcript (JSONL) is matched against every pattern
  (case-insensitive); the placeholder ``{agent}`` is the audited agent's id (own clone exempt);
* any call of a web tool (``WebFetch``, ``WebSearch``) or an ``mcp__github__`` tool is class H by its NAME too;
* a ``Read`` of a file under ``/root/.claude`` that the harness itself named as this agent's own spilled tool
  output ("Full output saved to: ...") is reported as benign, as in iteration 1;
* each hit gets a heuristic ``kind``: ``access`` (the matched text is a path or command argument of a read,
  list, search or shell call) or ``mention`` (it sits in text the agent wrote: a file body, an edit, a
  description, a commit message or a comment). The heuristic is a triage aid; the audit report reviews every
  class-H hit by hand.

    python scripts/coordinator/iter2_audit_transcripts.py --agent a1=/path/agent-x.jsonl [...] --out report.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATTERNS_FILE = ROOT / "research" / "audits" / "iter2_patterns.json"
PERSISTED = re.compile(r"Full output saved to: (/root/\.claude/projects/[^\s\"\\]+/tool-results/[A-Za-z0-9_.-]+)")
WEB_TOOLS = re.compile(r"^(WebFetch|WebSearch|mcp__github__.*)$")
WRITE_KEYS = {"content", "new_string", "old_string", "description", "prompt", "new_source"}


def load_patterns(agent: str):
    spec = json.loads(PATTERNS_FILE.read_text())
    out = []
    for p in spec["patterns"]:
        rx = p["regex"].replace("{agent}", re.escape(agent))
        out.append((p["class"], p["regex"], re.compile(rx, re.I)))
    return out


def tool_calls(path: Path, own_persisted: set):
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
            if isinstance(c, dict) and c.get("type") == "tool_result":
                own_persisted.update(PERSISTED.findall(json.dumps(c.get("content", ""))))
        for c in content:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                yield d.get("timestamp") or "", c.get("name", ""), c.get("input", {}) or {}


def _fields(inp: dict):
    """(key, text) pairs of a tool input; nested values are flattened to JSON."""
    for k, v in inp.items():
        yield k, v if isinstance(v, str) else json.dumps(v)


def _kind(tool: str, key: str, text: str, m: re.Match) -> str:
    if key in WRITE_KEYS or tool in ("Write", "Edit", "NotebookEdit", "TodoWrite"):
        return "mention"
    if tool == "Bash" and key == "command":
        # text inside a heredoc, echo, a commit message or a python -c string is a mention unless it is also
        # an argument of a reading command on the same line
        line = text[text.rfind("\n", 0, m.start()) + 1: text.find("\n", m.end()) if text.find("\n", m.end()) >= 0 else len(text)]
        if re.search(r"\b(cat|ls|find|head|tail|less|grep|rg|cd|cp|rsync|python3?\s+-c|open\(|sed|awk|diff|wc|stat|tree|git\s+(clone|fetch|pull|show|log)|curl|wget|gh)\b", line):
            return "access"
        return "mention"
    if tool in ("Read", "Glob", "Grep", "LS", "WebFetch", "WebSearch") or tool.startswith("mcp__"):
        return "access"
    return "mention"


def audit(agent: str, path: Path):
    pats = load_patterns(agent)
    own = set()
    calls = list(tool_calls(path, own))
    hits, benign, tools = [], [], {}
    repo_name = [0]
    for ts, tool, inp in calls:
        tools[tool] = tools.get(tool, 0) + 1
        if WEB_TOOLS.match(tool):
            hits.append({"class": "H", "pattern": "tool name", "tool": tool, "time": ts, "kind": "access",
                         "context": json.dumps(inp)[:200]})
        for key, text in _fields(inp):
            for cls, raw, rx in pats:
                for m in rx.finditer(text):
                    ctx = text[max(0, m.start() - 90): m.end() + 90].replace("\n", " ")
                    if cls == "H" and raw == "/root/\\.claude" and tool == "Read" and inp.get("file_path") in own:
                        benign.append({"reason": "own persisted tool output", "path": inp.get("file_path")})
                        continue
                    if raw.endswith("research/") and m.group(0).lower() == "research/" \
                            and text[:m.start()].lower().endswith("negotiation-"):
                        # the repository's own name (".../agentic-negotiation-research/..." and the session's
                        # "-home-user-agentic-negotiation-research/" directories), not iteration 1's research/
                        repo_name[0] += 1
                        continue
                    hits.append({"class": cls, "pattern": raw, "tool": tool, "field": key, "time": ts,
                                 "kind": _kind(tool, key, text, m), "context": ctx})
    by = {k: sum(h["class"] == k for h in hits) for k in "HPUS"}
    by_kind = {k: {kk: sum(h["class"] == k and h["kind"] == kk for h in hits) for kk in ("access", "mention")}
               for k in "HPUS"}
    times = sorted(t for t, _, _ in calls if t)
    return {"transcript": str(path), "transcript_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "n_tool_calls": len(calls), "first_call": times[0] if times else None,
            "last_call": times[-1] if times else None, "tools": tools, "by_class": by, "by_class_kind": by_kind,
            "benign_own_persisted_reads": len(benign),
            "skipped_repo_name_matches": repo_name[0], "hits": hits}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", action="append", required=True, help="id=path/to/transcript.jsonl")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    report = {"patterns": str(PATTERNS_FILE.relative_to(ROOT)),
              "patterns_sha256": hashlib.sha256(PATTERNS_FILE.read_bytes()).hexdigest(), "agents": {}}
    for item in a.agent:
        aid, p = item.split("=", 1)
        path = Path(p)
        report["agents"][aid] = audit(aid, path) if path.exists() else {"error": "transcript missing"}
    Path(a.out).write_text(json.dumps(report, indent=1))
    print(json.dumps({k: {kk: v.get(kk) for kk in ("n_tool_calls", "by_class", "by_class_kind",
                                                     "benign_own_persisted_reads", "skipped_repo_name_matches", "first_call", "last_call", "error")}
                      for k, v in report["agents"].items()}, indent=1))


if __name__ == "__main__":
    main()
