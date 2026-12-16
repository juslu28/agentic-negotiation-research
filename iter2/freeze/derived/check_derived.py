"""Auditor check of the derived A* versions (run: PYTHONPATH=src python iter2/freeze/derived/check_derived.py).
Small off-ledger check (n = 200 and 2,000 per opponent and role); reports no payoffs."""
import hashlib, importlib.util, json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/coordinator"))
spec_ = importlib.util.spec_from_file_location("sel", ROOT / "scripts/coordinator/iter2_selection.py")
sel = importlib.util.module_from_spec(spec_); sys.modules["sel"] = sel; spec_.loader.exec_module(sel)
from negotiation.e2 import E2
from negotiation.engine import play_matches
from negotiation.core import SELLER, BUYER, Strategy, OFFER
from negotiation.tactics import tactic_spec

D = ROOT / "iter2/freeze/derived"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def entry(fn, cls):
    return {"kind": "file", "path": f"iter2/freeze/derived/{fn}", "class": cls, "params": {}, "source_sha256": sha(D / fn)}
cand = json.load(open(ROOT / "iter2/selection/candidates.json"))
astar_c = [c for c in cand["candidates"] if c["name"] == "g02/a5/main1"][0]
astar = sel.build_spec(astar_c, ROOT)
files = {"H1": ("a_star_h1.py", "OpenFloorH1"), "H2": ("a_star_h2.py", "OpenFloorH2"),
         "Htheory": ("a_star_htheory.py", "OpenFloorHtheory"), "distilled": ("a_star_distilled.py", "OpenFloorDistilled"),
         "instrumented": ("a_star_instrumented.py", "OpenFloorInstrumented")}
specs = {k: sel.build_spec({"name": f"A*_{k}", "entry": entry(*v), "author": "auditor", "class": "derived"}, ROOT) for k, v in files.items()}
opps = [tactic_spec("boulware", psi=0.2, margin=3), tactic_spec("conceder", psi=5.0, margin=8),
        tactic_spec("tft", mode="relative", initial_frac=0.15), tactic_spec("hardliner", margin=30),
        tactic_spec("nibbler", open_frac=0.4, nibble=3, accept_gap=2)]

# 1) every derived entry: 200 games per role per opponent, no invalid / IR violations
for k, s in specs.items():
    bad = 0
    for o in opps:
        r1 = play_matches(s, o, E2, 200, 11); r2 = play_matches(o, s, E2, 200, 12)
        bad += r1.invalid_seller + r1.ir_violations_seller + r2.invalid_buyer + r2.ir_violations_buyer
    print(f"load+play {k}: invalid/IR = {bad}")

class Shadow(Strategy):
    def __init__(self, a, b): self.a, self.b = a, b; self.name = "shadow"
    def reset_match(self, info):
        super().reset_match(info); self.a.reset_match(info); self.b.reset_match(info)
        self.dec = 0; self.same = 0; self.diffgame = np.zeros(info.n, bool)
    def start_game(self, st):
        super().start_game(st); self.a.start_game(st); self.b.start_game(st)
    def act(self, obs):
        x, y = self.a.act(obs), self.b.act(obs)
        act = np.asarray(obs.active, bool)
        eq = (x.kind == y.kind) & ((x.kind != OFFER) | (x.price == y.price))
        self.dec += int(act.sum()); self.same += int((eq & act).sum()); self.diffgame |= act & ~eq
        return x
    def end_game(self, e):
        self.a.end_game(e); self.b.end_game(e)

N = 2000
out = {}
for k in ("distilled", "instrumented"):
    res = {}
    for role in (SELLER, BUYER):
        dec = same = games = gsame = 0; counts = {}
        for i, o in enumerate(opps):
            sh = Shadow(astar.build(), specs[k].build())
            r = play_matches(sh, o, E2, N, 100 + i) if role == SELLER else play_matches(o, sh, E2, N, 200 + i)
            dec += sh.dec; same += sh.same; games += N; gsame += int((~sh.diffgame).sum())
            if k == "instrumented":
                for t, c in sh.b.fired:
                    for code in c[c >= 0]:
                        counts[int(code)] = counts.get(int(code), 0) + 1
        res[role] = dict(decisions=dec, identical_decisions=same, share_decisions=round(same / dec, 4),
                         games=games, identical_games=gsame, share_games=round(gsame / games, 4))
        if k == "instrumented":
            rules = specs[k].build().rules
            res[role]["rule_counts"] = {rules[c]: n for c, n in sorted(counts.items())}
    out[k] = res
print(json.dumps(out, indent=1))
