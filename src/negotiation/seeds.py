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

Final-evaluation keys (``FINAL_KEYS``; optional when a file is loaded, so files
written before they existed still load; an accessor raises ``KeyError`` when its
key is absent; ``negotiation.final`` requires all of them):

* ``final_E0``, ``final_S1``, ``final_S2``, ``final_S3``: the base seeds of the
  final evaluation in E0 and the sensitivity environments. Held-out opponent
  number r (its 0-based index in ``heldout/manifest_r.json``) plays every
  ranking-set member on ``final_opponent(env, r) = derive(final_<env>, r)``
  (common random numbers within an opponent, independent simulation error
  across opponents; protocol 10.1);
* ``bootstrap``: the cluster bootstrap seed (protocol 10.1). The power projection
  of protocol 10.2 uses ``power_projection = derive(bootstrap, 1)`` and its skew
  check ``skew_projection = derive(bootstrap, 2)``;
* ``dirichlet``: the Dirichlet(1) reweighting seed (protocol 10.3);
* ``oracle_runs`` (3 ints) and ``oracle_reeval``: the oracle O_B seeds. The fixed
  oracle code (``oracle.final_oracle``, hashed in protocol 13) derives every O_B
  seed from ONE integer and a tag (``docs/oracle_spec.md`` section 1: family run
  r of role i from tag 20 + 10 i + r, selection 4, final re-evaluation 5, white-box
  7, self-play 8), so ``oracle = oracle_runs[0]`` is that integer for every target;
  ``oracle_runs[1:]`` and ``oracle_reeval`` have accessors but no O_B role;
* ``x200``: the X_200 seed (``oracle.x200`` derives tag 6 from it);
* ``heldout_fit``: the seed of the HELDOUT human-model fits (not used by the
  final evaluation).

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

__all__ = ["ENV_VAR", "KEYS", "FINAL_KEYS", "FINAL_ENVS", "Seeds", "load_seeds", "new_seed_file", "derive"]

ENV_VAR = "NEGOTIATION_SEEDS"
KEYS = {"arena_ai": G_MAX, "odev_ai": G_MAX, "stop_rule_rescore": G_MAX, "selection_S": None,
        "tie_break_odev": None, "control_seeds": 5, "tuning_b": None, "tuning_c": None}
# Final evaluation (optional at load time; required by negotiation.final): key -> list length or None.
FINAL_KEYS = {"final_E0": None, "final_S1": None, "final_S2": None, "final_S3": None, "bootstrap": None,
              "oracle_runs": 3, "oracle_reeval": None, "x200": None, "dirichlet": None, "heldout_fit": None}
FINAL_ENVS = ("E0", "S1", "S2", "S3")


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
        for k, length in {**KEYS, **{k: v for k, v in FINAL_KEYS.items() if k in data}}.items():
            v = data[k]
            if length is None:
                _check_int(k, v)
            else:
                if not isinstance(v, list) or len(v) != length:
                    raise ValueError(f"seed {k!r} must be a list of {length} ints")
                for x in v:
                    _check_int(k, x)
        self.data = {k: data[k] for k in KEYS}
        self.data.update({k: data[k] for k in FINAL_KEYS if k in data})   # optional final-evaluation keys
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

    # -- final evaluation (protocol 8 step 8, 9, 10) ------------------------------
    def _final(self, key: str):
        if key not in self.data:
            raise KeyError(f"seed file {self.source} lacks the final-evaluation key {key!r}")
        return self.data[key]

    def has_final_keys(self) -> bool:
        return all(k in self.data for k in FINAL_KEYS)

    def final(self, env: str) -> int:
        """Base seed of the final evaluation in ``env`` (E0, S1, S2 or S3)."""
        if env not in FINAL_ENVS:
            raise ValueError(f"unknown final environment {env!r}")
        return self._final(f"final_{env}")

    def final_opponent(self, env: str, index: int) -> int:
        """Engine seed of held-out opponent ``index`` (0-based, manifest order) in ``env``; every
        ranking-set member shares it (protocol 10.1)."""
        return derive(self.final(env), int(index))

    @property
    def bootstrap(self) -> int:
        return self._final("bootstrap")

    @property
    def power_projection(self) -> int:
        """Seed of the power projection (protocol 10.2): derive(bootstrap, 1)."""
        return derive(self.bootstrap, 1)

    @property
    def skew_projection(self) -> int:
        """Seed of the skew check of the projection (protocol 10.2): derive(bootstrap, 2)."""
        return derive(self.bootstrap, 2)

    @property
    def dirichlet(self) -> int:
        return self._final("dirichlet")

    def oracle_runs(self, r: int) -> int:
        return self._final("oracle_runs")[int(r)]

    @property
    def oracle_reeval(self) -> int:
        return self._final("oracle_reeval")

    @property
    def oracle(self) -> int:
        """The one integer seed passed to ``oracle.final_oracle`` for every target: oracle_runs[0]."""
        return self.oracle_runs(0)

    @property
    def x200(self) -> int:
        return self._final("x200")

    @property
    def heldout_fit(self) -> int:
        return self._final("heldout_fit")

    def final_values(self) -> dict:
        """The final-evaluation keys and values (all required)."""
        return {k: self._final(k) for k in FINAL_KEYS}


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
