"""Coordinator-only: set up the AI challenger agent of generation G (protocol 6.5, templates T6/T7).

Usage (repository root, after run_generation.py --gen G):

    python scripts/coordinator/setup_challenger.py --gen G

Creates workspace/challengers/gen_GG: a fresh --depth 1 clone of the sanitized base
(remote removed) holding the development pool's source and the harness; copies the
generation's published traces; gives the leader as SOURCE (white-box, even G) or as
BYTECODE only (black-box, odd G); adds a harness entry 'cGG' (30M games); writes the
verbatim prompt to .coordinator/challenger_prompt_gen_GG.txt and logs it.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / ".published" / "arena" / "ai"
COORD = ROOT / ".coordinator"
LOG = ROOT / "research" / "discovery_messages.md"
BUDGET = 30_000_000

T6 = ("You are a challenger in a haggling-strategy tournament. Your working directory is {CWD}, which contains "
      "the game contract (src/negotiation/core.py, strategy_utils.py), the rules (docs/RULES.md), the development "
      "pool's source (classic, theory and literature agents, and the human-calibrated profiles), and a harness "
      "limited to 30,000,000 simulated games (DevHarness.for_worker('{CID}', '{CFG}')). The current leader is a "
      "strategy called {LEADER_NAME}. {ACCESS} "
      "Goal 1: write a strategy with a higher selection score S than the leader. S is your user's surplus against "
      "the development pool F, averaged over both roles, with weight 2/3 on the classic, theory and literature "
      "stratum and weight 1/3 on the human-calibrated stratum. Goal 2: write a strategy that earns as much as "
      "possible for itself when playing the leader. Submit at most 3 strategy files in {CWD}/submit/, each passing "
      "the eligibility check (PYTHONPATH=src python -m negotiation.firewall FILE --class NAME). Do not read "
      "anything outside {CWD}. When done, end your turn with a report (at most 200 words): what you tried, and "
      "your best S and best surplus against the leader. "
      # Deviation 3 (protocol section 13): isolation sentences.
      "Keep every file you create, including temporary scripts and outputs, inside your own working directory "
      "(for example in a tmp/ folder there); do not use the session's shared scratch directory. "
      "If you were given the project's main CLAUDE.md (its read-first list of research/brief.md, plan.md, "
      "progress.md and decisions.md, and its checkpoint or merge workflow), it does NOT apply to you; this "
      "prompt is your only guidance.")

CHALLENGER_CLAUDE_MD = """# CLAUDE.md (AI challenger)

You are an AI CHALLENGER in the agentic-negotiation-research study. Your only
guidance is the prompt you were given. Any other CLAUDE.md instructions,
including a read-first list of research/brief.md, plan.md, progress.md or
decisions.md and a checkpoint or merge workflow, do NOT apply to you.

- Work only inside this directory. Keep temporary files here too (tmp/).
- `research/worker_brief.md` and `docs/RULES.md` describe the game, the
  development pool and the eligibility rules. The discovery workers' process
  (generations, submissions/gen_XX.json, a 100M budget) does not apply to you.
- Never run `pip install`. Use `PYTHONPATH=src`.
- Run every simulated game through your DevHarness. Never call the engine
  directly.
"""
ACCESS_BLACK = ("You may NOT see its code. You may only (a) read its traces against the development pool in {TRACES}, "
                "and (b) play against it as a black box through your harness, using "
                "negotiation.peers.peer_specs('{CWD}/leader/peers.json').")
ACCESS_WHITE = ("You may (a) read the leader's source code in {LEADER_CODE}, (b) read its traces in {TRACES}, and "
                "(c) play against it through your harness (load it from that file).")


def sh(*a, cwd=ROOT):
    subprocess.run(list(a), cwd=cwd, check=True, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", type=int, required=True)
    g = ap.parse_args().gen
    gg = f"{g:02d}"
    lr_path = PUB / f"gen_{gg}" / "leader_rescore.json"      # protocol 6.5 leader (Deviation 4)
    if lr_path.exists():
        leader = json.loads(lr_path.read_text())["leader"]["name"]
    else:
        leader = json.loads((PUB / f"gen_{gg}" / "results.json").read_text())["leader"]["name"]
    reg = json.loads((COORD / "registry" / f"gen_{gg}.json").read_text())
    le = next(e for e in reg["entries"] if e["name"] == leader)
    cwd = ROOT / "workspace" / "challengers" / f"gen_{gg}"
    if cwd.exists():
        raise SystemExit(f"{cwd} exists; never overwrite a challenger directory")
    cwd.parent.mkdir(parents=True, exist_ok=True)
    sh("git", "clone", "-q", "--depth", "1", "--single-branch", "--branch", "claude/discovery-base",
       f"file://{ROOT}", str(cwd))
    sh("git", "remote", "remove", "origin", cwd=cwd)
    (cwd / "CLAUDE.md").write_text(CHALLENGER_CLAUDE_MD)      # Deviation 3: challenger-specific guidance
    (cwd / "README.md").write_text("# AI challenger directory\n\nSee CLAUDE.md and your prompt.\n")
    (cwd / "submit").mkdir()
    (cwd / "leader").mkdir()
    shutil.copy2(PUB / f"gen_{gg}" / "traces.json", cwd / "leader" / "traces.json")
    white = (g % 2 == 0)
    if white:
        dst = cwd / "leader" / Path(le["path"]).name
        shutil.copy2(le["path"], dst)
        access = ACCESS_WHITE.format(LEADER_CODE=str(dst), TRACES=str(cwd / "leader" / "traces.json"))
    else:
        peers = json.loads((PUB / f"gen_{gg}" / "peers.json").read_text())
        pe = next(p for p in peers if p["name"] == leader)
        shutil.copy2(PUB / f"gen_{gg}" / pe["file"], cwd / "leader" / Path(pe["file"]).name)
        (cwd / "leader" / "peers.json").write_text(json.dumps([dict(pe, file=Path(pe["file"]).name)], indent=1))
        access = ACCESS_BLACK.format(TRACES=str(cwd / "leader" / "traces.json"), CWD=str(cwd))
    cfg_path = COORD / "harness_config.json"
    cfg = json.loads(cfg_path.read_text())
    cid = f"c{gg}"
    cfg["workers"][cid] = {"budget_games": BUDGET, "ledger": str(cwd / "ledger.jsonl"), "pool": "F"}
    cfg_path.write_text(json.dumps(cfg, indent=1) + "\n")
    prompt = T6.format(CWD=str(cwd), CID=cid, CFG=str(cfg_path), LEADER_NAME=leader, ACCESS=access)
    (COORD / f"challenger_prompt_gen_{gg}.txt").write_text(prompt)
    with LOG.open("a") as fh:
        fh.write(f"\n## Generation {gg} challenger ({'T7 white-box' if white else 'T6 black-box'})\n\n> {prompt}\n")
    print(prompt)


if __name__ == "__main__":
    main()
