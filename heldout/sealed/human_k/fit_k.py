"""Fit variant K (SEALED): build the K profile file from one partition.

    python fit_k.py                      # DEV  -> profiles/human_k_dev.json
    python fit_k.py --heldout            # HELDOUT -> profiles/human_k_heldout.json
                                         # refuses unless freeze/manifest.json exists

K's "fit" is the set of human decision records and empirical level ratios
that the case-based policy resamples, together with fixed hyperparameters
(grid, distance scales, k, cell penalty). The HELDOUT fit uses exactly the
same code and hyperparameters on HELDOUT posts and produces the same 12
category x target-band profiles.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kdata  # noqa: E402
from negotiation.data import craigslist as cl  # noqa: E402

DEV_OUT = HERE / "profiles" / "human_k_dev.json"
HELDOUT_OUT = HERE / "profiles" / "human_k_heldout.json"

HYPER = {
    "k": 30,
    "x_edges": [0.03, 0.06, 0.10, 0.15, 0.20, 0.30, 0.40, 0.55, 0.75],
    "x_centers": [0.015, 0.045, 0.08, 0.125, 0.175, 0.25, 0.35, 0.475, 0.65, 0.875],
    "kopp_edges": [0.15, 0.40, 0.70],
    "kopp_centers": [-1.0, 0.07, 0.27, 0.55, 0.85],     # first entry = "no concession yet"
    "cown_edges": [0.05, 0.15, 0.30],
    "cown_centers": [0.02, 0.10, 0.22, 0.45],
    "none_code": -0.3,                                   # feature value for "no concession yet"
    "scale": {"x": 0.08, "r": 0.67, "kopp": 0.25, "cown": 0.15},
    "cell_penalty": 1.0,
    "min_cell_draws": 40,
}


class HeldoutLocked(PermissionError):
    pass


def _round(xs, nd=5):
    return [None if (isinstance(v, float) and np.isnan(v)) else round(float(v), nd) for v in xs]


def build(dialogues, label: str) -> dict:
    rec = kdata.records(dialogues)
    dec = {r: {k: (_round(v) if k in ("x", "kopp", "cown", "kappa") else [int(t) for t in v])
               for k, v in rec["decisions"][r].items()} for r in rec["decisions"]}
    # JSON has no NaN: store "no concession yet" as null, restore on load
    out = {
        "meta": {
            "variant": "K", "fitted_on": label,
            "n_dialogues": len(dialogues),
            "n_posts": len({d.post_id for d in dialogues}),
            "n_decisions": {r: len(dec[r]["act"]) for r in dec},
            "repo_commit": _repo_commit(),
            "note": "sealed held-out opponent model; never shown to discovery workers",
        },
        "hyper": HYPER,
        "cells": list(kdata.CELLS),
        "cell_counts": {c: sum(kdata.cell_of(d) == c for d in dialogues) for c in kdata.CELLS},
        "decisions": dec,
        "first": {"act": [int(a) for a in rec["first"]["act"]], "rho": _round(rec["first"]["rho"]),
                  "cell": [int(c) for c in rec["first"]["cell"]]},
        "omega": {"v": _round(rec["omega"]["v"]), "cell": [int(c) for c in rec["omega"]["cell"]]},
        "level": {r: {"v": _round(b["v"]), "cell": [int(c) for c in b["cell"]]}
                  for r, b in rec["level"].items()},
    }
    return out


def _repo_commit() -> str:
    try:
        root = Path(cl.__file__).resolve().parents[3]
        return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
    except Exception:  # pragma: no cover
        return "unknown"


def _restore_nan(rec: dict) -> dict:
    for r in rec["decisions"]:
        rec["decisions"][r]["kopp"] = [np.nan if v is None else v for v in rec["decisions"][r]["kopp"]]
    rec["first"]["rho"] = [np.nan if v is None else v for v in rec["first"]["rho"]]
    return rec


def fit(partition: str = "dev", allow_heldout: bool = False, write: bool = True) -> dict:
    if partition == "heldout":
        if not allow_heldout:
            raise HeldoutLocked("K HELDOUT fit requires allow_heldout=True after the freeze")
        if not cl.FREEZE_MANIFEST.exists():
            raise HeldoutLocked(f"no freeze manifest at {cl.FREEZE_MANIFEST}; HELDOUT stays locked")
    elif partition != "dev":
        raise ValueError("partition must be 'dev' or 'heldout'")
    ds = kdata.load_partition(partition, allow_heldout=allow_heldout)
    rec = build(ds, partition.upper())
    if write:
        path = DEV_OUT if partition == "dev" else HELDOUT_OUT
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, separators=(",", ":"), sort_keys=True) + "\n")
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--heldout", action="store_true",
                    help="fit on HELDOUT posts (only after the freeze manifest exists)")
    args = ap.parse_args(argv)
    rec = fit("heldout" if args.heldout else "dev", allow_heldout=args.heldout)
    print(json.dumps(rec["meta"], indent=1))
    print("cells:", rec["cell_counts"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
