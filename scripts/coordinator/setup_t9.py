"""Coordinator-only: the T9 AI challengers (protocol 9.1 (iii); D-008: one white-box agent per target).

    python scripts/coordinator/setup_t9.py setup      # after Manifest 2 (post-freeze add-on)
    python scripts/coordinator/setup_t9.py evaluate   # after both agents have submitted

setup
    The targets A* and C* of ``freeze/ranking_set.json`` go to ``workspace/t9/x1`` and ``x2`` by a coin
    flip (``secrets``), which is kept in ``.coordinator/t9_assignment.json`` and revealed only in the results.
    Each directory is a fresh ``--depth 1`` clone of ``claude/discovery-base`` (the T6/T7 base: game contract,
    rules, the development pool's source and the harness), with its remote removed. It also holds:
    - the challenger CLAUDE.md;
    - ``target/delegate_x.py``: the target's code as class ``DelegateX``. A file target's docstrings and
      comments are stripped (``ast.unparse``) and a string ``name`` attribute becomes "delegate_x", so that
      its origin is not named; a parametric target becomes a
      wrapper of ``ParametricDelegate`` with the decoded parameters;
    - a harness entry ``x1`` or ``x2`` (30,000,000 games, pool F).

    Before writing, setup checks that every ``delegate_x.py`` plays exactly like the frozen member: identical
    payoffs and action logs in both roles against 8 F members, n = 300, E0. The prompt is T7 with Goal 2 only
    (protocol Appendix C T9). The target is named only "delegate X", and the source is given in place of
    traces, since no arena traces exist for C*. Prompts are written to ``.coordinator/t9_prompt_xK.txt`` and
    logged in ``research/t9_messages.md``.
evaluate
    1. Runs the production eligibility check on every ``submit/*.py``.
    2. Plays each eligible submission against the FROZEN target spec in E0 (n = 50,000 per role; seed
       ``oracle_reeval`` of the production seed file, the seed of O_B's final re-evaluation).
    3. Writes ``t9/results.json`` with the assignment revealed: U(attacker; d) and U(d; attacker), both per
       role and role-averaged, and the deal rate.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "coordinator"))
from setup_challenger import CHALLENGER_CLAUDE_MD  # noqa: E402

COORD = ROOT / ".coordinator"
WORK = ROOT / "workspace" / "t9"
LOG = ROOT / "research" / "t9_messages.md"
ASSIGN = COORD / "t9_assignment.json"
BUDGET = 30_000_000
T9 = ("You are a challenger in a haggling-strategy tournament. Your working directory is {CWD}, which contains "
      "the game contract (src/negotiation/core.py, strategy_utils.py), the rules (docs/RULES.md), the development "
      "pool's source (classic, theory and literature agents, and the human-calibrated profiles), and a harness "
      "limited to 30,000,000 simulated games (DevHarness.for_worker('{CID}', '{CFG}')). The target is a strategy "
      "called delegate X. You may (a) read delegate X's source code in {TARGET}, and (b) play against it through "
      "your harness (load it from that file). "
      "Goal: write a strategy that earns as much as possible for itself when playing delegate X, averaged over "
      "both roles. Submit at most 3 strategy files in {CWD}/submit/, each passing the eligibility check "
      "(PYTHONPATH=src python -m negotiation.firewall FILE --class NAME). Do not read anything outside {CWD}. "
      "When done, end your turn with a report (at most 200 words): what you tried, and your best surplus against "
      "delegate X. "
      "Keep every file you create, including temporary scripts and outputs, inside your own working directory "
      "(for example in a tmp/ folder there); do not use the session's shared scratch directory. "
      "If you were given the project's main CLAUDE.md (its read-first list of research/brief.md, plan.md, "
      "progress.md and decisions.md, and its checkpoint or merge workflow), it does NOT apply to you; this "
      "prompt is your only guidance.")


def sh(*a, cwd=ROOT):
    subprocess.run(list(a), cwd=cwd, check=True, capture_output=True, text=True)


class _Strip(ast.NodeTransformer):
    def __init__(self, old):
        self.old = old

    def _doc(self, node):
        self.generic_visit(node)
        b = node.body
        if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) \
                and isinstance(b[0].value.value, str):
            node.body = b[1:] or [ast.Pass()]
        return node

    visit_Module = visit_FunctionDef = visit_AsyncFunctionDef = _doc

    def visit_ClassDef(self, node):
        node = self._doc(node)
        if node.name == self.old:
            node.name = "DelegateX"
        return node

    def visit_Assign(self, node):     # a class attribute ``name = "<origin>"`` names the author
        self.generic_visit(node)
        if any(isinstance(t, ast.Name) and t.id == "name" for t in node.targets) \
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            node.value = ast.Constant("delegate_x")
        return node

    def visit_Name(self, node):
        if node.id == self.old:
            node.id = "DelegateX"
        return node


def target_source(member: dict) -> str:
    e = member["entry"]
    if e["kind"] == "file":
        tree = _Strip(e["class"]).visit(ast.parse((ROOT / e["path"]).read_text()))
        src = ast.unparse(ast.fix_missing_locations(tree)) + "\n"
        if e.get("params"):
            src += (f"\n_PARAMS = {e['params']!r}\n\nclass _Bound(DelegateX):\n    def __init__(self, **kw):\n"
                    f"        super().__init__(**{{**_PARAMS, **kw}})\nDelegateX = _Bound\n")
        return src
    if e["kind"] == "parametric":
        from negotiation.arena import _parametric_params
        p = _parametric_params(dict(e, name=member["name"])).as_dict()
        return ("from negotiation.parametric import ParametricDelegate, ParametricParams\n\n"
                f"PARAMS = ParametricParams(**{json.dumps(p, indent=4)})\n\n\n"
                "class DelegateX(ParametricDelegate):\n    def __init__(self, **kw):\n"
                "        super().__init__(params=PARAMS, **kw)\n")
    raise SystemExit(f"{member['name']}: unsupported entry kind {e['kind']}")


def frozen_spec(member: dict):
    from negotiation.final import build_spec
    return build_spec(member["name"], member["entry"], member.get("author") or "ranking-set", ROOT)   # as final.py


def check_identical(member: dict, path: Path) -> None:
    from negotiation import engine
    from negotiation.firewall import load_strategy
    from negotiation.oracle import E0
    from negotiation.pools import dev_pool
    a, b = frozen_spec(member), load_strategy(str(path), "DelegateX", name="delegate_x")
    f_specs, _ = dev_pool()
    for j, f in enumerate(f_specs[:: max(1, len(f_specs) // 8)][:8]):
        for seller_is_target in (True, False):
            pair = [(a, f), (b, f)] if seller_is_target else [(f, a), (f, b)]
            r = [engine.play_matches(s, bb, E0, n=300, seed=7100 + j, record=True) for s, bb in pair]
            same = all(np.array_equal(getattr(r[0], k), getattr(r[1], k)) for k in ("seller_payoff", "buyer_payoff"))
            for side in ("seller_log", "buyer_log"):
                la, lb = getattr(r[0], side), getattr(r[1], side)
                same &= all(np.array_equal(getattr(la, k), getattr(lb, k))
                            for k in ("moved", "kind", "price", "claim", "claim_value"))
            if not same:
                raise SystemExit(f"{member['name']}: delegate_x.py differs from the frozen member vs {f.name}")


def setup():
    if WORK.exists():
        raise SystemExit(f"{WORK} exists; never overwrite challenger directories")
    if not (ROOT / "freeze" / "manifest2.json").exists():
        raise SystemExit("run after Manifest 2")
    rs = json.loads((ROOT / "freeze" / "ranking_set.json").read_text())
    by = {m["name"]: m for m in rs["members"]}
    tg = [rs["roles"]["A_star"], rs["roles"]["C_star"]]
    if secrets.randbelow(2):
        tg.reverse()
    assign = {"x1": tg[0], "x2": tg[1], "note": "coin flip by secrets.randbelow(2); private until evaluation"}
    tmp = COORD / "t9_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    srcs = {}
    for cid, nm in (("x1", tg[0]), ("x2", tg[1])):
        p = tmp / f"{cid}_delegate_x.py"
        p.write_text(target_source(by[nm]))
        check_identical(by[nm], p)
        srcs[cid] = p
    ASSIGN.write_text(json.dumps(assign, indent=1))
    cfg_path = COORD / "harness_config.json"
    cfg = json.loads(cfg_path.read_text())
    with LOG.open("a") as fh:
        fh.write("# T9 AI challengers (protocol 9.1 (iii); D-008)\n\nPost-freeze add-on, reported separately. "
                 "Each agent is a fresh Sonnet agent with the prompt below, verbatim. The target's identity "
                 "(A* or C*) is kept private until evaluation.\n")
    for cid in ("x1", "x2"):
        cwd = WORK / cid
        cwd.parent.mkdir(parents=True, exist_ok=True)
        sh("git", "clone", "-q", "--depth", "1", "--single-branch", "--branch", "claude/discovery-base",
           f"file://{ROOT}", str(cwd))
        sh("git", "remote", "remove", "origin", cwd=cwd)
        (cwd / "CLAUDE.md").write_text(CHALLENGER_CLAUDE_MD)
        (cwd / "README.md").write_text("# AI challenger directory\n\nSee CLAUDE.md and your prompt.\n")
        (cwd / "submit").mkdir()
        (cwd / "target").mkdir()
        dst = cwd / "target" / "delegate_x.py"
        shutil.copy2(srcs[cid], dst)
        cfg["workers"][cid] = {"budget_games": BUDGET, "ledger": str(cwd / "ledger.jsonl"), "pool": "F"}
        prompt = T9.format(CWD=str(cwd), CID=cid, CFG=str(cfg_path), TARGET=str(dst))
        (COORD / f"t9_prompt_{cid}.txt").write_text(prompt)
        with LOG.open("a") as fh:
            fh.write(f"\n## Challenger {cid} (white-box)\n\n```text\n{prompt}\n```\n")
    cfg_path.write_text(json.dumps(cfg, indent=1) + "\n")
    shutil.rmtree(tmp)
    print("T9 set up: workspace/t9/x1, x2; prompts in .coordinator/t9_prompt_x*.txt")


def evaluate(processes: int = 2):
    from negotiation import engine
    from negotiation.firewall import check_strategy, load_strategy
    from negotiation.oracle import E0
    out = ROOT / "t9" / "results.json"
    if out.exists():
        raise SystemExit(f"{out} exists; T9 is evaluated once")
    seeds = json.loads(Path(os.environ["NEGOTIATION_SEEDS"]).read_text())
    seed = seeds["oracle_reeval"]
    seed = int(seed[0] if isinstance(seed, list) else seed)
    assign = json.loads(ASSIGN.read_text())
    rs = json.loads((ROOT / "freeze" / "ranking_set.json").read_text())
    by = {m["name"]: m for m in rs["members"]}
    res = {"format": "t9-results/v1", "assignment": assign, "n_per_role": 50_000, "config": "E0",
           "seed_key": "oracle_reeval", "challengers": {}}
    for cid in ("x1", "x2"):
        target = by[assign[cid]]
        d = frozen_spec(target)
        rows = []
        for f in sorted((WORK / cid / "submit").glob("*.py")):
            ok, rep, cls = True, None, None
            try:
                cls = [n.name for n in ast.parse(f.read_text()).body
                       if isinstance(n, ast.ClassDef) and not n.name.startswith("_")][-1]   # most-derived public class
                rep = check_strategy(str(f), cls, n=2000, speed_limit=0.5, speed_n=10_000)
                ok = rep.passed() if callable(rep.passed) else bool(rep.passed)
            except Exception as exc:  # noqa: BLE001
                ok, rep = False, f"{type(exc).__name__}: {exc}"
            row = {"file": f.name, "eligible": ok}
            if ok:
                s = load_strategy(str(f), cls, name=f.stem)
                rs_ = engine.play_matches(s, d, E0, n=50_000, seed=seed)      # attacker sells
                rb_ = engine.play_matches(d, s, E0, n=50_000, seed=seed + 1)  # attacker buys
                ua = (float(rs_.seller_payoff.mean()), float(rb_.buyer_payoff.mean()))
                ud = (float(rs_.buyer_payoff.mean()), float(rb_.seller_payoff.mean()))
                row.update(U_attacker={"seller": ua[0], "buyer": ua[1], "mean": sum(ua) / 2},
                           U_target={"buyer": ud[0], "seller": ud[1], "mean": sum(ud) / 2},
                           deal_rate={"attacker_sells": float(np.mean(rs_.deal)), "attacker_buys": float(np.mean(rb_.deal))})
            else:
                row["check"] = str(rep)[:2000]
            rows.append(row)
        res["challengers"][cid] = {"target": assign[cid], "submissions": rows}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1)[:3000])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("setup", "evaluate"))
    a = ap.parse_args()
    setup() if a.cmd == "setup" else evaluate()
