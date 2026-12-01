"""Coordinator-only: finish an interrupted oracle validity re-run (scripts/coordinator/oracle_validity.py).

    PYTHONHASHSEED=0 PYTHONPATH=src python scripts/coordinator/oracle_validity_resume.py OUTDIR

It runs the same job list with the same job function, imported unchanged from oracle_validity.py,
and skips every job whose output file already exists in OUTDIR. Every job is deterministic given its
arguments, so a resumed run gives the same files as an uninterrupted one.
"""
import multiprocessing as mp
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1]
import oracle_validity as ov  # noqa: E402  (reads OUTDIR from sys.argv[1])

if __name__ == "__main__":
    jobs = [("jb", "JB", 0.0)]
    jobs += [("final", n, q) for n in ("boulware", "PP", "AGD", "D", "CSB") for q in (0.0, 0.05)]
    jobs += [("t4", n, q) for n in ("boulware", "PP", "D", "CSB", "AGD") for q in (0.0, 0.05)]
    jobs += [("jb", "JB", 0.05)]
    todo = [j for j in jobs if not os.path.exists(f"{OUT}/{j[0]}_{j[1]}_q{j[2]}.json")]
    print(f"{len(jobs) - len(todo)} of {len(jobs)} jobs already done; running {len(todo)}", flush=True)
    with mp.get_context("fork").Pool(4) as pool:
        for msg in pool.imap_unordered(ov.job, todo):
            print(msg, flush=True)
