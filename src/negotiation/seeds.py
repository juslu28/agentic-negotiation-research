"""Production seeds, read at runtime from a JSON file that is never committed.

The coordinator keeps the file outside git and passes its path with
``--seeds PATH`` or the environment variable ``NEGOTIATION_SEEDS``. Keys:

* ``arena_ai``: 12 ints, the CRN seed of arena generation g = 0..11;
* ``odev_ai``: 12 ints, the O_dev seed of the AI arm's challenger round g;
* ``stop_rule_rescore``: 12 ints, the seed of the fresh re-scoring of the
  previous leader and the new submissions for the beaten check of generation g;
* ``selection_S``: the seed of S at N_SELECT;
* ``tie_break_odev``: the O_dev seed for selection tie-breaks;
* ``control_seeds``: 5 ints, one per control replicate (1..5);
* ``tuning_b``, ``tuning_c``: the seeds of the static and adaptive tuning runs.

Sub-seeds (lineages, generations, phases) are derived from these with
``numpy.random.SeedSequence``, so knowing the code reveals nothing. Results
files record the seeds they used, written only after the run.

``python -m negotiation.seeds --new PATH`` writes a fresh file from OS entropy
(refuses to overwrite).
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path

import numpy as np

from .discovery_config import G_MAX

__all__ = ["ENV_VAR", "KEYS", "Seeds", "load_seeds", "new_seed_file", "derive"]

ENV_VAR = "NEGOTIATION_SEEDS"
KEYS = {"arena_ai": G_MAX, "odev_ai": G_MAX, "stop_rule_rescore": G_MAX, "selection_S": None,
        "tie_break_odev": None, "control_seeds": 5, "tuning_b": None, "tuning_c": None}


def derive(base: int, *keys: int) -> int:
    """A 32-bit sub-seed of ``base`` for ``keys`` (SeedSequence spawn-key style)."""
    ss = np.random.SeedSequence([int(base), *[int(k) for k in keys]])
    return int(ss.generate_state(1, dtype=np.uint32)[0])


def _check_int(k, v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError(f"seed {k!r} must be a non-negative integer, got {v!r}")
    return v


class Seeds:
    """Validated accessors for the production seeds."""

    def __init__(self, data: dict, source: str = "<memory>"):
        missing = [k for k in KEYS if k not in data]
        if missing:
            raise KeyError(f"seed file {source} lacks {missing}")
        for k, length in KEYS.items():
            v = data[k]
            if length is None:
                _check_int(k, v)
            else:
                if not isinstance(v, list) or len(v) != length:
                    raise ValueError(f"seed {k!r} must be a list of {length} ints")
                for x in v:
                    _check_int(k, x)
        self.data = {k: data[k] for k in KEYS}
        self.source = source

    # -- AI arm ---------------------------------------------------------------
    def arena(self, g: int) -> int:
        return self.data["arena_ai"][int(g)]

    def odev_ai(self, g: int) -> int:
        return self.data["odev_ai"][int(g)]

    def stop_rule_rescore(self, g: int) -> int:
        return self.data["stop_rule_rescore"][int(g)]

    # -- selection --------------------------------------------------------------
    @property
    def selection(self) -> int:
        return self.data["selection_S"]

    @property
    def tie_break_odev(self) -> int:
        return self.data["tie_break_odev"]

    # -- control (replicate K = 1..5) -------------------------------------------
    def control(self, replicate: int) -> int:
        return self.data["control_seeds"][int(replicate) - 1]

    def control_eval(self, replicate: int, g: int) -> int:
        """CRN seed of the control objective in generation g (shared by the replicate's lineages)."""
        return derive(self.control(replicate), 1, g)

    def control_lineage(self, replicate: int, lineage: int) -> int:
        """CMA-ES seed of lineage ``lineage`` (0-based)."""
        return derive(self.control(replicate), 2, lineage)

    def control_search(self, replicate: int, lineage: int) -> int:
        """Uniform random-search seed of lineage ``lineage``."""
        return derive(self.control(replicate), 3, lineage)

    def control_odev(self, replicate: int, g: int) -> int:
        """Seed of the descriptive O_dev run on the control leader of generation g."""
        return derive(self.control(replicate), 4, g)

    # -- tuned baselines -------------------------------------------------------
    def tuning(self, family: str) -> int:
        return self.data[{"static": "tuning_b", "adaptive": "tuning_c"}[family]]

    def tune_eval(self, family: str, phase: int) -> int:
        return derive(self.tuning(family), 1, phase)

    def tune_search(self, family: str, stream: int = 0) -> int:
        return derive(self.tuning(family), 2, stream)


def load_seeds(path=None) -> Seeds:
    """Seeds from ``path``, else from ``$NEGOTIATION_SEEDS``; a clear error if neither is set."""
    if isinstance(path, Seeds):
        return path
    if isinstance(path, dict):
        return Seeds(path)
    path = path or os.environ.get(ENV_VAR)
    if not path:
        raise RuntimeError(f"production seeds are not committed: pass --seeds PATH or set ${ENV_VAR}")
    p = Path(path)
    return Seeds(json.loads(p.read_text()), str(p))


def new_seed_file(path) -> dict:
    """Write a fresh seed file from OS entropy (refuses to overwrite)."""
    p = Path(path)
    if p.exists():
        raise FileExistsError(f"{p} exists")
    r = lambda: secrets.randbits(32)  # noqa: E731
    data = {k: (r() if n is None else [r() for _ in range(n)]) for k, n in KEYS.items()}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1))
    os.chmod(p, 0o600)
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.seeds")
    ap.add_argument("--new", metavar="PATH", help="write a fresh seed file (keep it outside git)")
    ap.add_argument("--check", metavar="PATH", help="validate a seed file")
    a = ap.parse_args(argv)
    if a.new:
        new_seed_file(a.new)
        print(f"wrote {a.new} (keep it outside git; pass it with --seeds or ${ENV_VAR})")
    elif a.check:
        s = load_seeds(a.check)
        print(f"{s.source}: valid ({', '.join(KEYS)})")
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
