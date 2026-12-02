"""Coordinator-only: re-run the oracle validity checks (protocol 9.5, "again before the final run").

This is the script that produced docs/oracle_spec.md section 9 before discovery (kept verbatim below
the header), run again before the final evaluation on the Deviation-5 oracle:

    PYTHONHASHSEED=0 python scripts/coordinator/oracle_validity.py OUTDIR

Compare OUTDIR with the pre-discovery results (scripts/coordinator/oracle_validity_compare.py).
"""
import json, sys, time, traceback, multiprocessing as mp
import numpy as np
OUT = sys.argv[1]

def targets():
    from negotiation import baselines as bl, theory_delegates as td, oracle as o
    return {"boulware": bl.boulware_spec(), "PP": td.pp_spec(), "D": td.d_spec(), "CSB": td.csb_spec(),
            "AGD": td.agd_spec(), "JB": o.jittered_boulware_spec()}

def job(args):
    kind, name, q = args
    from negotiation import oracle as o
    from negotiation.core import EnvConfig
    t0 = time.perf_counter()
    tg = targets()[name]
    try:
        if kind == "final":
            cfg = o.E0 if q else o.Q0
            res = o.final_oracle(tg, cfg)
            det = all(res.whitebox_stats["deterministic"].values())
            out = res.summary()
            out["ceiling"] = o.ceiling_check(res, det)
            out["ms"] = o.ms_check(tg, res.cstar_spec, cfg)
            out["ms"].pop("d_match", None)
        elif kind == "t4":
            out = o.t4_regret(tg, q)
        elif kind == "jb":        # stochastic control: white-box vs jittered Boulware, d sells
            cfg = o.E0 if q else o.Q0
            wb = o.whitebox_spec(tg)
            rs = o.role_stats(wb, tg, o.BUYER, cfg, 5000, o._derive(o.DEFAULT_SEED, 5))
            fam = o.family_search(tg, o.BUYER, cfg, 2000, 2000, o._derive(o.DEFAULT_SEED, 21))
            rf = o.role_stats(fam.spec(tg), tg, o.BUYER, cfg, 5000, o._derive(o.DEFAULT_SEED, 5))
            out = dict(whitebox=rs.as_dict(), family=rf.as_dict(), stats=dict(wb.meta["design"].stats))
        out["elapsed"] = time.perf_counter() - t0
    except Exception:
        out = dict(error=traceback.format_exc())
    def conv(x):
        if isinstance(x, dict): return {str(k): conv(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)): return [conv(v) for v in x]
        if isinstance(x, (np.floating, np.integer, np.bool_)): return x.item()
        if isinstance(x, np.ndarray): return x.tolist()
        return x
    with open(f"{OUT}/{kind}_{name}_q{q}.json", "w") as f:
        json.dump(conv(out), f, indent=1, default=str)
    return f"{kind} {name} {q} done in {time.perf_counter() - t0:.0f} s"

if __name__ == "__main__":
    jobs = [("jb", "JB", 0.0)]
    jobs += [("final", n, q) for n in ("boulware", "PP", "AGD", "D", "CSB") for q in (0.0, 0.05)]
    jobs += [("t4", n, q) for n in ("boulware", "PP", "D", "CSB", "AGD") for q in (0.0, 0.05)]
    jobs += [("jb", "JB", 0.05)]
    with mp.get_context("fork").Pool(4) as pool:
        for msg in pool.imap_unordered(job, jobs):
            print(msg, flush=True)
