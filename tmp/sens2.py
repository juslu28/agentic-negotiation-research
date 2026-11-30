import sys
sys.path.insert(0, "tools"); sys.path.insert(0, "src")
from evaluate import harness, summarize
from negotiation.harness import Candidate, named_config
h = harness()
for cfg_name in ("S3", "S2", "S1"):
    cfg = named_config(cfg_name)
    for path, cls in (("strategies/gen02/probe_c.py", "ProbeC"), ("strategies/gen03/probe_d.py", "ProbeD")):
        r = h.evaluate(Candidate(path, cls, {}), config=cfg, n=500, seed=4711)
        s = summarize(r.results)
        print(f"{cfg.name:16s} {cls}: S={s['S']:.3f} L={s['L']:.3f} H={s['H']:.3f}", flush=True)
