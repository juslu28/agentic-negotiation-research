"""Round-robin tournaments and meta-game helpers.

``round_robin`` plays every ordered (seller, buyer) pairing of a list of
StrategySpecs with the same seed (common random numbers: identical private
values and breakdown draws in every pairing) and collects

* ``S[i, j]``: mean seller payoff per game when i sells to j;
* ``B[i, j]``: mean buyer payoff per game when i buys from j;
* ``M = (S + B) / 2``: i's payoff averaged over both roles against j (the
  symmetrized meta-game of ``research/theory_scoping.md`` section 4);
* standard errors of all three at the MATCH level (a match's K games share
  strategy instances and are correlated). ``M_se`` uses, for each match index
  r, the paired average of i's seller payoff in (i sells to j) and i's buyer
  payoff in (j sells to i): both pairings use the same draws;
* per ordered pairing [seller i, buyer j]: deal rate, mean price, mean end
  turn, breakdown / walk / deadline / invalid rates, efficiency (realized
  surplus / first-best surplus) and each side's captured share of the
  first-best surplus, and the IR-violation counts.

Work is split into unordered pairs {i, j} (both role orders in one task) and
run in parallel with multiprocessing. Each spec is built once into a pristine
prototype, which is deep-copied for every pairing instead of re-running
possibly expensive factories.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import dataclasses
import json
import multiprocessing as mp
import pathlib
import sys
import time
import traceback
import warnings
from dataclasses import dataclass, field

import numpy as np

from . import runtime
from .core import EnvConfig, StrategySpec
from .engine import InvalidPlay, play_matches

__all__ = ["TournamentResult", "round_robin", "replicator_dynamics", "STAT_KEYS", "InvalidPlay", "main"]

STAT_KEYS = (
    "deal_rate", "mean_price", "mean_end_turn", "mean_deal_turn", "late_deal_share", "breakdown_rate",
    "walk_rate", "seller_walk_rate", "buyer_walk_rate", "deadline_rate", "invalid_rate", "efficiency",
    "seller_fb_share", "buyer_fb_share", "seller_payoff", "buyer_payoff", "invalid_seller",
    "invalid_buyer", "ir_violations_seller", "ir_violations_buyer",
)


@dataclass
class TournamentResult:
    names: list
    config: EnvConfig
    n: int
    seed: int
    include_self_play: bool
    S: np.ndarray
    B: np.ndarray
    M: np.ndarray
    S_se: np.ndarray
    B_se: np.ndarray
    M_se: np.ndarray
    stats: dict = field(default_factory=dict)    # key -> [N, N] array, [seller i, buyer j]
    families: list = field(default_factory=list)
    elapsed: float = float("nan")
    # Match-level SE of each row mean of M (per match index r, i's payoff averaged over its
    # opponents; exact under common random numbers, unlike combining the M_se entries).
    M_row_se: np.ndarray | None = None
    # [N, n] per-match row means behind M_row_se; kept in memory only (not in the JSON).
    row_per_match: np.ndarray | None = field(default=None, repr=False)

    @property
    def N(self) -> int:
        return len(self.names)

    def row_difference(self, i, j) -> tuple:
        """(mean of M[i, :] - mean of M[j, :], paired match-level SE). Common random numbers
        make this far more precise than the two rows' separate SEs suggest."""
        if self.row_per_match is None:
            raise ValueError("per-match rows are not stored (e.g. after from_json)")
        i = self.index(i) if isinstance(i, str) else i
        j = self.index(j) if isinstance(j, str) else j
        d = self.row_per_match[i] - self.row_per_match[j]
        return float(d.mean()), _match_se(d)

    def index(self, name: str) -> int:
        return self.names.index(name)

    def leaderboard(self) -> list:
        """Rows sorted by ``mean`` = mean of M[i, :] over the opponents played (incl. self-play
        if played). ``se_match`` is simulation uncertainty (over match draws, given this pool);
        ``se_opponent`` = SD of M[i, :] / sqrt(#opponents) treats the opponents as a sample."""
        rows = []
        for i, nm in enumerate(self.names):
            m = self.M[i][np.isfinite(self.M[i])]
            k = m.size
            rows.append(dict(
                name=nm, mean=float(m.mean()) if k else float("nan"),
                se_match=float(self.M_row_se[i]) if self.M_row_se is not None else float("nan"),
                se_opponent=float(m.std(ddof=1) / np.sqrt(k)) if k > 1 else float("nan"),
                n_opponents=int(k)))
        return sorted(rows, key=lambda r: -r["mean"])

    def format_matrix(self, which: str = "M", digits: int = 2, width: int = 7) -> str:
        A = getattr(self, which)
        short = [nm[: width - 1] for nm in self.names]
        lw = max(len(s) for s in self.names)
        lines = [" " * lw + " " + "".join(f"{s:>{width}}" for s in short)]
        for i, nm in enumerate(self.names):
            cells = "".join(f"{x:>{width}.{digits}f}" if np.isfinite(x) else f"{'-':>{width}}" for x in A[i])
            lines.append(f"{nm:<{lw}} {cells}")
        return "\n".join(lines)

    # -- serialization -------------------------------------------------------
    def to_dict(self) -> dict:
        return dict(
            version=1, names=list(self.names), families=list(self.families), n=self.n, seed=self.seed,
            include_self_play=self.include_self_play, elapsed=_num(self.elapsed),
            config=_config_to_dict(self.config),
            **{k: _mat(getattr(self, k)) for k in ("S", "B", "M", "S_se", "B_se", "M_se")},
            stats={k: _mat(v) for k, v in self.stats.items()},
            M_row_se=None if self.M_row_se is None else [_num(x) for x in self.M_row_se],
        )

    def to_json(self, path=None, indent=None) -> str:
        text = json.dumps(self.to_dict(), indent=indent, allow_nan=False)
        if path is not None:
            pathlib.Path(path).write_text(text)
        return text

    @classmethod
    def from_dict(cls, d: dict) -> "TournamentResult":
        return cls(
            names=list(d["names"]), config=_config_from_dict(d["config"]), n=int(d["n"]), seed=int(d["seed"]),
            include_self_play=bool(d["include_self_play"]),
            **{k: _unmat(d[k]) for k in ("S", "B", "M", "S_se", "B_se", "M_se")},
            stats={k: _unmat(v) for k, v in d.get("stats", {}).items()},
            families=list(d.get("families", [])),
            elapsed=float("nan") if d.get("elapsed") is None else float(d["elapsed"]),
            M_row_se=None if d.get("M_row_se") is None else np.array(
                [np.nan if x is None else x for x in d["M_row_se"]], dtype=np.float64),
        )

    @classmethod
    def from_json(cls, text_or_path) -> "TournamentResult":
        s = str(text_or_path)
        if not s.lstrip().startswith("{"):
            s = pathlib.Path(s).read_text()
        return cls.from_dict(json.loads(s))


def _num(x):
    x = float(x)
    return x if np.isfinite(x) else None


def _mat(A) -> list:
    return [[_num(x) for x in row] for row in np.asarray(A, dtype=np.float64)]


def _unmat(m) -> np.ndarray:
    return np.array([[np.nan if x is None else x for x in row] for row in m], dtype=np.float64)


def _config_to_dict(cfg: EnvConfig) -> dict:
    d = dataclasses.asdict(cfg)
    d["seller_cost_grid"] = list(d["seller_cost_grid"])
    d["buyer_value_grid"] = list(d["buyer_value_grid"])
    return d


def _config_from_dict(d: dict) -> EnvConfig:
    d = dict(d)
    d["seller_cost_grid"] = tuple(d["seller_cost_grid"])
    d["buyer_value_grid"] = tuple(d["buyer_value_grid"])
    return EnvConfig(**d)


# ---------------------------------------------------------------------------
# Workers
# ---------------------------------------------------------------------------
_CTX: dict = {}


def _init_worker(prototypes, specs, config, n, seed):
    _CTX.update(prototypes=prototypes, specs=specs, config=config, n=n, seed=seed)


def _fresh(i):
    try:
        return copy.deepcopy(_CTX["prototypes"][i])
    except Exception:  # not deep-copyable: rebuild from the spec
        return _CTX["specs"][i].build()


def _match_se(x: np.ndarray) -> float:
    return float(x.std(ddof=1) / np.sqrt(x.size)) if x.size > 1 else float("nan")


def _run_task(task):
    i, j = task
    names = [s.name for s in _CTX["specs"]]
    try:
        cfg, n, seed = _CTX["config"], _CTX["n"], _CTX["seed"]
        r_ij = play_matches(_fresh(i), _fresh(j), cfg, n, seed)
        out = {"pairs": {(i, j): r_ij.summary()}, "M": {}}
        s_ij = r_ij.seller_payoff.mean(axis=1)
        b_ij = r_ij.buyer_payoff.mean(axis=1)
        out["m"] = {}
        if i == j:
            m = (s_ij + b_ij) / 2.0
            out["M"][(i, i)] = (float(m.mean()), _match_se(m))
            out["m"][(i, i)] = m
        else:
            r_ji = play_matches(_fresh(j), _fresh(i), cfg, n, seed)
            out["pairs"][(j, i)] = r_ji.summary()
            s_ji = r_ji.seller_payoff.mean(axis=1)
            b_ji = r_ji.buyer_payoff.mean(axis=1)
            m_ij = (s_ij + b_ji) / 2.0    # i sells to j, i buys from j
            m_ji = (s_ji + b_ij) / 2.0
            out["M"][(i, j)] = (float(m_ij.mean()), _match_se(m_ij))
            out["M"][(j, i)] = (float(m_ji.mean()), _match_se(m_ji))
            out["m"][(i, j)] = m_ij
            out["m"][(j, i)] = m_ji
        return out
    except Exception as e:  # make the failing pairing obvious, across process boundaries
        raise RuntimeError(f"pairing {names[i]!r} vs {names[j]!r} failed: {e!r}\n{traceback.format_exc()}") from None


def _refuse_invalid(names, stats) -> None:
    """Raise InvalidPlay if any strategy made an invalid action or an IR violation in any pairing."""
    bad = []
    for i, si in enumerate(names):
        for j, bj in enumerate(names):
            if np.isnan(stats["invalid_seller"][i, j]):
                continue                                  # pairing not played
            s_inv, s_ir = int(stats["invalid_seller"][i, j]), int(stats["ir_violations_seller"][i, j])
            b_inv, b_ir = int(stats["invalid_buyer"][i, j]), int(stats["ir_violations_buyer"][i, j])
            if s_inv or s_ir:
                bad.append(f"{si!r} as seller vs {bj!r}: {s_inv} invalid actions, {s_ir} IR violations")
            if b_inv or b_ir:
                bad.append(f"{bj!r} as buyer vs {si!r}: {b_inv} invalid actions, {b_ir} IR violations")
    if bad:
        raise InvalidPlay("round robin refused: strategies made invalid or individually irrational "
                          "actions\n  " + "\n  ".join(bad))


def round_robin(specs, config: EnvConfig, n: int, seed: int, processes: int = 4,
                include_self_play: bool = True, progress: bool = False,
                start_method: str | None = None) -> TournamentResult:
    """Play every ordered (seller, buyer) pairing of ``specs`` with common random numbers.

    Refuses (raises :class:`InvalidPlay`) if any strategy made an invalid action
    or an individual-rationality violation in any pairing. ``processes <= 1`` runs in-process. ``start_method`` defaults to "fork"
    where available (specs may then use closures/lambdas as factories);
    "forkserver" or "spawn" require picklable specs and prototypes.
    """
    specs = list(specs)
    if not all(isinstance(s, StrategySpec) for s in specs):
        raise TypeError("round_robin expects StrategySpec objects")
    names = [s.name for s in specs]
    if len(set(names)) != len(names):
        raise ValueError("strategy names must be unique")
    N = len(names)
    t0 = time.time()
    prototypes = [s.build() for s in specs]
    tasks = [(i, j) for i in range(N) for j in range(i, N) if include_self_play or i != j]
    init = (prototypes, specs, config, int(n), int(seed))
    results = []
    if processes is None or processes <= 1 or len(tasks) <= 1:
        saved = dict(_CTX)
        _init_worker(*init)
        try:
            for k, task in enumerate(tasks):
                results.append(_run_task(task))
                if progress:
                    print(f"\r{k + 1}/{len(tasks)} pairs", end="", file=sys.stderr)
        finally:
            _CTX.clear()
            _CTX.update(saved)
    else:
        methods = mp.get_all_start_methods()
        method = start_method or ("fork" if "fork" in methods else "spawn")
        ctx = mp.get_context(method)
        chunk = max(1, len(tasks) // (processes * 8))
        with warnings.catch_warnings():
            # Python >= 3.12 warns when forking a multi-threaded process. Here the
            # extra threads are the idle OpenBLAS pools that numpy/scipy start at
            # import (OpenBLAS registers fork handlers); workers do no BLAS work,
            # and tests check that parallel results equal serial ones.
            warnings.filterwarnings("ignore", message=r".*use of fork\(\) may lead to deadlocks.*",
                                    category=DeprecationWarning)
            # fork children inherit this interpreter's hash secret; spawned ones get PYTHONHASHSEED=0
            env = runtime.hashseed_environ() if method != "fork" else contextlib.nullcontext()
            with env, ctx.Pool(processes, initializer=_init_worker, initargs=init) as pool:
                for k, r in enumerate(pool.imap_unordered(_run_task, tasks, chunksize=chunk)):
                    results.append(r)
                    if progress:
                        print(f"\r{k + 1}/{len(tasks)} pairs", end="", file=sys.stderr)
    if progress:
        print(file=sys.stderr)

    nanmat = lambda: np.full((N, N), np.nan)
    S, B, M, S_se, B_se, M_se = (nanmat() for _ in range(6))
    stats = {k: nanmat() for k in STAT_KEYS}
    row_sum = np.zeros((N, int(n)))
    row_cnt = np.zeros(N)
    for r in results:
        for (i, j), m in r["m"].items():
            row_sum[i] += m
            row_cnt[i] += 1
        for (i, j), summ in r["pairs"].items():
            S[i, j], S_se[i, j] = summ["seller_payoff"], summ["seller_payoff_se"]
            B[j, i], B_se[j, i] = summ["buyer_payoff"], summ["buyer_payoff_se"]
            for k in STAT_KEYS:
                stats[k][i, j] = summ[k]
        for (i, j), (m, se) in r["M"].items():
            M[i, j], M_se[i, j] = m, se
    _refuse_invalid(names, stats)
    row_mean = row_sum / np.maximum(row_cnt, 1)[:, None]
    M_row_se = np.array([_match_se(row_mean[i]) if row_cnt[i] else np.nan for i in range(N)])
    return TournamentResult(names=names, config=config, n=int(n), seed=int(seed),
                            include_self_play=include_self_play, S=S, B=B, M=M, S_se=S_se, B_se=B_se,
                            M_se=M_se, stats=stats, families=[s.family for s in specs],
                            elapsed=time.time() - t0, M_row_se=M_row_se, row_per_match=row_mean)


def replicator_dynamics(M, x0=None, step: float = 0.01, iters: int = 20000) -> np.ndarray:
    """Discrete replicator dynamics x <- x + step * x * (Mx - x'Mx), as in the scoping script."""
    M = np.asarray(M, dtype=np.float64)
    if not np.all(np.isfinite(M)):
        raise ValueError("M must be finite (play self-play pairings)")
    x = np.full(M.shape[0], 1.0 / M.shape[0]) if x0 is None else np.asarray(x0, dtype=np.float64).copy()
    for _ in range(iters):
        fit = M @ x
        x = x + step * x * (fit - x @ fit)
        x = np.clip(x, 0.0, None)
        x /= x.sum()
    return x


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m negotiation.tournament",
                                 description="Round-robin tournament among the baseline strategies.")
    ap.add_argument("--demo", action="store_true", help="play the default baseline set and print the meta-game")
    ap.add_argument("--n", type=int, default=2000, help="matches per pairing")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--q", type=float, default=0.05)
    ap.add_argument("--T", type=int, default=20)
    ap.add_argument("--K", type=int, default=1)
    ap.add_argument("--processes", type=int, default=4)
    ap.add_argument("--json", type=str, default=None, help="write the TournamentResult JSON here")
    args = ap.parse_args(argv)
    if not args.demo:
        ap.print_help()
        return 0
    from .baselines import baseline_specs

    cfg = EnvConfig(T=args.T, q=args.q, K=args.K)
    res = round_robin(baseline_specs(), cfg, n=args.n, seed=args.seed, processes=args.processes)
    print(f"Baseline meta-game: E0 with T={cfg.T}, q={cfg.q}, K={cfg.K}; n={args.n} matches per "
          f"ordered pairing, seed={args.seed}, {res.elapsed:.1f}s")
    print("\nM[i, j] = row i's mean payoff per game against column j, averaged over both roles "
          "(points; first-best surplus is 16.67 per game)\n")
    print(res.format_matrix("M"))
    print("\nLeaderboard: mean of M over all opponents; SE over match draws (simulation) and over")
    print("opponents (SD of the row / sqrt(#opponents); depends on the pool):")
    for rank, row in enumerate(res.leaderboard(), 1):
        print(f"  {rank:2d}. {row['name']:<18} {row['mean']:6.2f}   SE match {row['se_match']:.2f}"
              f"   SE opponent {row['se_opponent']:.2f}")
    x = replicator_dynamics(res.M)
    mix = ", ".join(f"{nm} {w:.2f}" for nm, w in zip(res.names, x) if w > 0.005)
    print(f"\nReplicator dynamics from the uniform mix (20,000 steps of 0.01): {mix}")
    eff = res.stats["efficiency"]
    print(f"Efficiency across pairings: median {np.nanmedian(eff):.2f}, min {np.nanmin(eff):.2f}")
    if args.json:
        res.to_json(args.json, indent=1)
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
