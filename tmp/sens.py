import sys
sys.path.insert(0, "tools"); sys.path.insert(0, "src")
from evaluate import harness, summarize
from negotiation.harness import Candidate, named_config
h = harness()
for cfg_name in ("S3", "S2"):
    cfg = named_config(cfg_name)
    for path, cls in (("strategies/gen00/probe_a.py", "ProbeA"), ("strategies/gen01/probe_b.py", "ProbeB")):
        r = h.evaluate(Candidate(path, cls, {}), config=cfg, n=500, seed=4711)
        s = summarize(r.results)
        print(f"{cfg.name:16s} {cls}: S={s['S']:.3f} L={s['L']:.3f} H={s['H']:.3f} charged={r.games_charged}", flush=True)
