"""Exploitability oracle O_B and development challenger O_dev (protocol sections 6.5 and 9).

The full specification (every number, grid, tolerance and fallback) is ``docs/oracle_spec.md``;
this module implements it. Payoffs are in price points per game. ``U(a; b)`` is a's surplus
against b averaged over the two roles with equal weight; ``U_role(a; b)`` is a's surplus in one
role (a sells to b, or a buys from b).

Part 1 (this section): CRN payoffs, the per-role family search and O_dev.

* :func:`pair_stats` / :func:`role_stats` / :func:`own_surplus`: payoffs with common random
  numbers (the same engine seed for every candidate and both role orders).
* :class:`RoleSplit`: a challenger that plays one StrategySpec when it sells and another when it
  buys (seller-role and buyer-role challengers are searched and selected separately).
* :func:`family_spec`: a member of the 26-parameter family (:mod:`negotiation.parametric`); the
  delegate rescales its point-valued parameters itself, so nothing is pre-scaled here.
* :class:`CMAES`: self-contained numpy (mu/mu_w, lambda)-CMA-ES with the defaults of Hansen's
  tutorial (2016), maximizing, on the unit cube.
* :func:`family_search`: ONE independent search run for ONE role (spec section 2).
* :func:`dev_challenger`: O_dev (protocol 6.5): one run per role, the leader's clone always in
  the set, the per-role winners combined, re-evaluated on a fresh seed at n = 20,000.
"""
from __future__ import annotations

import dataclasses
import functools
import math
import time
from dataclasses import dataclass

import numpy as np

from .core import BUYER, SELLER, EnvConfig, Strategy, StrategySpec
from .engine import play_matches
from .parametric import DIM, THEORY_PARAMS, ParametricDelegate, ParametricParams, decode, encode

__all__ = [
    "E0", "Q0", "CEILING", "CEILING_DET_Q0", "FIRST_BEST", "SECOND_BEST", "SECOND_BEST_EFFICIENCY",
    "ROLES", "PairStats", "pair_stats", "RoleStats", "role_stats", "own_surplus", "RoleSplit",
    "role_split_spec", "clone_spec", "family_spec", "CMAES", "anchor_points",
    "SearchRun", "family_search", "ChallengerResult", "dev_challenger",
]

E0 = EnvConfig(T=20, q=0.05, K=1, claims_enabled=False, name="E0")
Q0 = dataclasses.replace(E0, q=0.0, name="E0_q0")
ROLES = (SELLER, BUYER)
CEILING = 8.4575                 # Myerson optimal-mechanism bound on S_adv per role, any q (protocol 9.5)
CEILING_DET_Q0 = 8.3325          # best deterministic posted price; the bound for deterministic d at q = 0
FIRST_BEST = 16.665              # first-best surplus per game (both roles together)
SECOND_BEST = 14.1997            # Myerson-Satterthwaite second best
SECOND_BEST_EFFICIENCY = 0.852   # protocol 9.5 (iii) threshold (14.1997 / 16.665 = 0.85207)
PENALTY = 10.0                   # CMA-ES box penalty, points per squared unit outside the cube
SIGMA0 = 0.3                     # CMA-ES initial step size (unit cube)
FRAC_RANDOM = 0.2                # share of a run's budget spent on anchors + uniform draws
_TIE = 1e-12


def _derive(seed: int, tag: int) -> int:
    """A non-negative 31-bit engine seed derived from (seed, tag)."""
    return int(np.random.SeedSequence([int(seed), int(tag)]).generate_state(1, dtype=np.uint32)[0] >> 1)


def _other(role: str) -> str:
    return BUYER if role == SELLER else SELLER


# ---------------------------------------------------------------------------
# Payoffs with common random numbers
# ---------------------------------------------------------------------------
def _se(x: np.ndarray) -> float:
    return float(x.std(ddof=1) / math.sqrt(x.size)) if x.size > 1 else float("nan")


def _ratio_se(num: np.ndarray, den: np.ndarray) -> float:
    """Delta-method standard error of sum(num) / sum(den) over iid matches."""
    if num.size < 2 or den.sum() <= 0:
        return float("nan")
    r = num.sum() / den.sum()
    return float(np.std(num - r * den, ddof=1) / math.sqrt(num.size) / den.mean())


@dataclass
class RoleStats:
    """c (challenger) in ``role`` against d: per-game payoffs (match-level standard errors)."""

    role: str
    u_c: float
    u_d: float
    se_c: float
    se_d: float
    deal_rate: float
    efficiency: float
    invalid_c: int
    ir_violations_c: int
    n: int
    seed: int
    c_match: np.ndarray = None   # per-match payoffs (for paired differences); not serialized
    d_match: np.ndarray = None

    def as_dict(self) -> dict:
        return {k: v for k, v in dataclasses.asdict(self).items() if k not in ("c_match", "d_match")}


def role_stats(c, d, role: str, config: EnvConfig = E0, n: int = 2000, seed: int = 0) -> RoleStats:
    """c plays ``role`` against d (n matches, engine seed ``seed``)."""
    if role == SELLER:
        r = play_matches(c, d, config, n, seed)
        cm, dm = r.seller_payoff.mean(axis=1), r.buyer_payoff.mean(axis=1)
        inv, irv = r.invalid_seller, r.ir_violations_seller
    elif role == BUYER:
        r = play_matches(d, c, config, n, seed)
        cm, dm = r.buyer_payoff.mean(axis=1), r.seller_payoff.mean(axis=1)
        inv, irv = r.invalid_buyer, r.ir_violations_buyer
    else:
        raise ValueError(f"unknown role {role!r}")
    fb = float(r.first_best_surplus.sum())
    return RoleStats(role=role, u_c=float(cm.mean()), u_d=float(dm.mean()), se_c=_se(cm), se_d=_se(dm),
                     deal_rate=float(r.deal.mean()),
                     efficiency=float(r.realized_surplus.sum()) / fb if fb > 0 else float("nan"),
                     invalid_c=int(inv), ir_violations_c=int(irv), n=int(n), seed=int(seed),
                     c_match=cm, d_match=dm)


@dataclass
class PairStats:
    """c against d in both roles (CRN: both role orders use the same seed).

    ``u_c`` = U(c; d), ``u_d`` = U(d; c); standard errors pair match r of the two role orders.
    """

    u_c: float
    u_d: float
    se_c: float
    se_d: float
    seller: RoleStats            # c sells
    buyer: RoleStats             # c buys
    n: int
    seed: int

    def as_dict(self) -> dict:
        return dict(u_c=self.u_c, u_d=self.u_d, se_c=self.se_c, se_d=self.se_d, n=self.n, seed=self.seed,
                    seller=self.seller.as_dict(), buyer=self.buyer.as_dict())


def pair_stats(c, d, config: EnvConfig = E0, n: int = 2000, seed: int = 0) -> PairStats:
    s = role_stats(c, d, SELLER, config, n, seed)
    b = role_stats(c, d, BUYER, config, n, seed)
    uc, ud = 0.5 * (s.c_match + b.c_match), 0.5 * (s.d_match + b.d_match)
    return PairStats(u_c=float(uc.mean()), u_d=float(ud.mean()), se_c=_se(uc), se_d=_se(ud), seller=s, buyer=b,
                     n=int(n), seed=int(seed))


def own_surplus(c, d, config: EnvConfig = E0, n: int = 2000, seed: int = 0) -> float:
    """U(c; d): c's surplus per game against d, averaged over both roles (CRN)."""
    return pair_stats(c, d, config, n, seed).u_c


# ---------------------------------------------------------------------------
# Challenger plumbing
# ---------------------------------------------------------------------------
class RoleSplit(Strategy):
    """Plays the StrategySpec ``seller`` when selling and ``buyer`` when buying."""

    name = "role_split"

    def __init__(self, seller: StrategySpec, buyer: StrategySpec):
        self.specs = {SELLER: seller, BUYER: buyer}

    def reset_match(self, info) -> None:
        super().reset_match(info)
        self.inner = self.specs[info.role].build()
        self.inner.reset_match(info)

    def start_game(self, start) -> None:
        super().start_game(start)
        self.inner.start_game(start)

    def act(self, obs):
        return self.inner.act(obs)

    def end_game(self, end) -> None:
        self.inner.end_game(end)


def role_split_spec(seller: StrategySpec, buyer: StrategySpec, name: str | None = None) -> StrategySpec:
    return StrategySpec(name=name or f"split({seller.name}|{buyer.name})",
                        factory=functools.partial(RoleSplit, seller, buyer), family="challenger",
                        meta={"seller": seller.name, "buyer": buyer.name,
                              "seller_meta": dict(seller.meta), "buyer_meta": dict(buyer.meta)})


def clone_spec(target: StrategySpec, name: str | None = None) -> StrategySpec:
    """d's clone: the target's own factory under a challenger name."""
    return StrategySpec(name=name or f"clone({target.name})", factory=target.factory, family="challenger",
                        meta={"clone_of": target.name})


def family_spec(theta, name: str | None = None) -> StrategySpec:
    """StrategySpec of the family member at unit-cube point ``theta`` (clipped). Point-valued
    parameters are NOT pre-scaled: ParametricDelegate rescales them by (price_max - price_min) / 100
    itself (parametric.point_scale), so the same vector means the same tactic at any price scale."""
    theta = np.clip(np.asarray(theta, dtype=np.float64), 0.0, 1.0)
    params = decode(theta)
    nm = name or "family(" + ",".join(f"{x:.4f}" for x in theta) + ")"
    return StrategySpec(name=nm, factory=functools.partial(ParametricDelegate, params), family="challenger",
                        meta={"theta": theta.tolist(), "params": params.as_dict()})


# ---------------------------------------------------------------------------
# CMA-ES
# ---------------------------------------------------------------------------
class CMAES:
    """(mu/mu_w, lambda)-CMA-ES, maximizing (Hansen, "The CMA Evolution Strategy: A Tutorial", 2016).

    lambda = 4 + floor(3 ln N), mu = lambda // 2, log-linear positive weights; c_c, c_s, c_1, c_mu
    and d_s as in the tutorial; eigendecomposition every lambda / (c_1 + c_mu) / N / 10
    evaluations. ``tell(x, order, flat)`` takes the candidates ranked best first (the caller
    ranks, so it can break ties); ``flat`` (the best and the ceil(0.7 lambda)-th fitness are
    equal) multiplies sigma by exp(0.2 + c_s / d_s). sigma is capped at 1 (the cube's width).
    """

    def __init__(self, x0, sigma0: float, seed: int, popsize: int | None = None):
        x0 = np.asarray(x0, dtype=np.float64)
        N = x0.size
        self.N = N
        self.lam = int(popsize) if popsize else 4 + int(3 * math.log(N))
        self.mu = self.lam // 2
        w = math.log((self.lam + 1) / 2.0) - np.log(np.arange(1, self.mu + 1))
        self.weights = w / w.sum()
        self.mueff = 1.0 / float(np.sum(self.weights ** 2))
        self.cc = (4 + self.mueff / N) / (N + 4 + 2 * self.mueff / N)
        self.cs = (self.mueff + 2) / (N + self.mueff + 5)
        self.c1 = 2 / ((N + 1.3) ** 2 + self.mueff)
        self.cmu = min(1 - self.c1, 2 * (self.mueff - 2 + 1 / self.mueff) / ((N + 2) ** 2 + self.mueff))
        self.damps = 1 + 2 * max(0.0, math.sqrt((self.mueff - 1) / (N + 1)) - 1) + self.cs
        self.chiN = math.sqrt(N) * (1 - 1 / (4 * N) + 1 / (21 * N ** 2))
        self.mean = x0.copy()
        self.sigma = float(sigma0)
        self.pc = np.zeros(N)
        self.ps = np.zeros(N)
        self.B = np.eye(N)
        self.D = np.ones(N)
        self.C = np.eye(N)
        self.invsqrtC = np.eye(N)
        self.gen = 0
        self.counteval = 0
        self._eigen_at = 0
        self.rng = np.random.default_rng(seed)

    def ask(self) -> np.ndarray:
        z = self.rng.standard_normal((self.lam, self.N))
        return self.mean + self.sigma * (z * self.D) @ self.B.T

    def tell(self, x: np.ndarray, order, flat: bool = False) -> None:
        N, mu = self.N, self.mu
        self.gen += 1
        self.counteval += x.shape[0]
        xs = x[np.asarray(order)[:mu]]
        old = self.mean
        self.mean = self.weights @ xs
        ymean = (self.mean - old) / self.sigma
        self.ps = (1 - self.cs) * self.ps + math.sqrt(self.cs * (2 - self.cs) * self.mueff) * (self.invsqrtC @ ymean)
        hsig = (np.linalg.norm(self.ps) / math.sqrt(1 - (1 - self.cs) ** (2 * self.gen)) / self.chiN
                < 1.4 + 2 / (N + 1))
        self.pc = (1 - self.cc) * self.pc + hsig * math.sqrt(self.cc * (2 - self.cc) * self.mueff) * ymean
        art = (xs - old) / self.sigma
        self.C = ((1 - self.c1 - self.cmu) * self.C
                  + self.c1 * (np.outer(self.pc, self.pc) + (1 - hsig) * self.cc * (2 - self.cc) * self.C)
                  + self.cmu * (art.T * self.weights) @ art)
        self.sigma *= math.exp((self.cs / self.damps) * (np.linalg.norm(self.ps) / self.chiN - 1))
        if flat:
            self.sigma *= math.exp(0.2 + self.cs / self.damps)
        self.sigma = min(self.sigma, 1.0)
        if self.counteval - self._eigen_at > self.lam / (self.c1 + self.cmu) / N / 10:
            self._eigen_at = self.counteval
            self.C = np.triu(self.C) + np.triu(self.C, 1).T
            d2, self.B = np.linalg.eigh(self.C)
            self.D = np.sqrt(np.maximum(d2, 1e-20))
            self.invsqrtC = (self.B / self.D) @ self.B.T

    @property
    def scale(self) -> float:
        """sigma times the largest axis of C."""
        return float(self.sigma * self.D.max())


def _better(a: tuple, b) -> bool:
    """(u_c, u_d) a beats b: higher u_c; ties (within 1e-12) toward lower u_d."""
    if b is None:
        return True
    if a[0] > b[0] + _TIE:
        return True
    return abs(a[0] - b[0]) <= _TIE and a[1] < b[1] - _TIE


# ---------------------------------------------------------------------------
# Family search (one run, one role)
# ---------------------------------------------------------------------------
def anchor_points() -> list:
    """Unit-cube anchors (spec section 2): D, PP, CSB, AGD, truthful Boulware / Linear / Conceder,
    and 'truthful-immediate' (opens at its reservation, accepts any IR offer)."""
    pts = [THEORY_PARAMS[k] for k in ("theory_D", "theory_PP", "theory_CSB", "theory_AGD")]
    pts += [ParametricParams(psi=0.2), ParametricParams(psi=1.0), ParametricParams(psi=5.0),
            ParametricParams(opening=1.0, accept_lookahead=1.0)]
    return [encode(p) for p in pts]


@dataclass
class SearchRun:
    """One family-search run for one role. Payoffs are on the run's search seed (selection-biased).

    ``best_theta`` is None when the target's clone won the run (``best_is_clone``).
    """

    role: str
    best_theta: np.ndarray | None
    best_is_clone: bool
    best_u_c: float
    best_u_d: float
    clone_u_c: float
    clone_u_d: float
    evals: int
    unique_evals: int
    eval_seed: int
    n: int
    config: EnvConfig
    trace: dict                  # per evaluation: phase, u_c, u_d, best_u_c so far, theta
    top: list                    # [(theta, u_c, u_d)] best distinct family points, best first
    elapsed: float

    def spec(self, target: StrategySpec, name: str | None = None) -> StrategySpec:
        if self.best_is_clone:
            return clone_spec(target, name)
        return family_spec(self.best_theta, name)

    def __repr__(self) -> str:
        return (f"SearchRun(role={self.role}, best_u_c={self.best_u_c:.4f}, best_u_d={self.best_u_d:.4f}, "
                f"clone={self.best_is_clone}, evals={self.evals}, n={self.n})")


def family_search(target: StrategySpec, role: str, config: EnvConfig = E0, n: int = 2000, evals: int = 1000,
                  seed: int = 0, frac_random: float = FRAC_RANDOM, anchors: bool = True, sigma0: float = SIGMA0,
                  include_clone: bool = True, top_k: int = 5, progress=None) -> SearchRun:
    """One independent CMA-ES plus random-search run maximizing U_role(c; d) (spec section 2).

    Budget ``evals`` single-role evaluations (n matches each, one engine seed for all: CRN). The
    clone costs 1, the anchors 8 and uniform draws fill ``frac_random`` of the budget; CMA-ES
    (sigma0 = 0.3, mean = the best family point so far) gets the rest and restarts from the k-th
    best distinct point (k = 2, 3, ...) when sigma * max(D) < 1e-4. Every proposal counts, also
    a repeat served from the cache. Ranking: higher u_c, ties toward lower u_d.
    """
    t0 = time.perf_counter()
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}")
    evals = int(evals)
    eval_seed = _derive(seed, 1)
    rng = np.random.default_rng(_derive(seed, 2))
    cache, seen = {}, {}
    tr_phase, tr_u, tr_d, tr_best, tr_theta = [], [], [], [], []
    best = None                                    # (u_c, u_d, theta or None)
    calls = 0

    def record(phase, theta, u_c, u_d):
        nonlocal best
        if best is None or _better((u_c, u_d), best[:2]):
            best = (u_c, u_d, theta)
        tr_phase.append(phase)
        tr_u.append(u_c)
        tr_d.append(u_d)
        tr_best.append(best[0])
        tr_theta.append(np.full(DIM, np.nan) if theta is None else theta)
        if progress is not None:
            progress(len(tr_u), best)

    def run(theta, phase):
        nonlocal calls
        clipped = np.clip(np.asarray(theta, dtype=np.float64), 0.0, 1.0)
        key = tuple(sorted(decode(clipped).as_dict().items()))
        hit = cache.get(key)
        if hit is None:
            calls += 1
            rs = role_stats(family_spec(clipped), target, role, config, n, eval_seed)
            hit = cache[key] = (rs.u_c, rs.u_d)
            seen[key] = (clipped, rs.u_c, rs.u_d)
        record(phase, clipped, *hit)
        return hit

    clone_u = (float("nan"), float("nan"))
    if include_clone and evals > 0:
        calls += 1
        rs = role_stats(clone_spec(target), target, role, config, n, eval_seed)
        clone_u = (rs.u_c, rs.u_d)
        record("clone", None, *clone_u)
    n_rand = max(0, min(evals - len(tr_u), int(round(frac_random * evals))))
    pts = anchor_points() if anchors else []
    for k in range(n_rand):
        run(pts[k] if k < len(pts) else rng.random(DIM), "anchor" if k < len(pts) else "random")

    restart = 0
    while len(tr_u) < evals:
        ranked = sorted(seen.values(), key=lambda s: (-s[1], s[2]))
        x0 = ranked[restart][0] if restart < len(ranked) else rng.random(DIM)
        es = CMAES(x0, sigma0, _derive(seed, 100 + restart))
        while len(tr_u) < evals:
            X = es.ask()
            k = min(es.lam, evals - len(tr_u))
            f = np.full(es.lam, -np.inf)
            tie = np.full(es.lam, np.inf)
            for j in range(k):
                u_c, u_d = run(X[j], f"cma{restart}")
                out = X[j] - np.clip(X[j], 0.0, 1.0)
                f[j] = u_c - PENALTY * float(out @ out)
                tie[j] = u_d
            if k < es.lam:
                break
            order = np.lexsort((tie, -f))
            qi = int(math.ceil(0.7 * es.lam)) - 1
            es.tell(X, order, flat=bool(f[order[0]] == f[order[qi]]))
            if es.scale < 1e-4:
                break
        restart += 1

    ranked = sorted(seen.values(), key=lambda s: (-s[1], s[2]))
    top = [(s[0], s[1], s[2]) for s in ranked[:max(1, int(top_k))]]
    trace = dict(phase=np.array(tr_phase), u_c=np.array(tr_u), u_d=np.array(tr_d), best_u_c=np.array(tr_best),
                 theta=np.array(tr_theta))
    is_clone = best[2] is None
    return SearchRun(role=role, best_theta=None if is_clone else best[2], best_is_clone=is_clone,
                     best_u_c=best[0], best_u_d=best[1], clone_u_c=clone_u[0], clone_u_d=clone_u[1],
                     evals=len(tr_u), unique_evals=calls, eval_seed=eval_seed, n=int(n), config=config,
                     trace=trace, top=top, elapsed=time.perf_counter() - t0)


# ---------------------------------------------------------------------------
# O_dev (protocol 6.5)
# ---------------------------------------------------------------------------
DEFAULT_SEED = 20261129


@dataclass
class ChallengerResult:
    """c*_dev: per-role search runs, the combined challenger and its fresh-seed re-evaluation.

    Attribute names follow ``negotiation.oracle_hook``: ``challenger`` (the spec), ``u_target``
    = U(d; c*) and ``u_challenger`` = U(c*; d), both on the fresh seed at ``reeval_n``.
    """

    spec: StrategySpec
    runs: dict                   # role -> SearchRun
    fresh: PairStats             # fresh seed, n = reeval_n (unbiased)
    config: EnvConfig
    n: int
    evals: int
    seed: int
    elapsed: float

    @property
    def challenger(self) -> StrategySpec:
        return self.spec

    @property
    def u_target(self) -> float:
        return self.fresh.u_d

    @property
    def u_challenger(self) -> float:
        return self.fresh.u_c

    def summary(self) -> dict:
        return dict(challenger=self.spec.name, U_c=self.fresh.u_c, U_d=self.fresh.u_d, se_c=self.fresh.se_c,
                    se_d=self.fresh.se_d, seller=self.fresh.seller.as_dict(), buyer=self.fresh.buyer.as_dict(),
                    search={r: dict(best_u_c=s.best_u_c, best_u_d=s.best_u_d, clone=s.best_is_clone,
                                    clone_u_c=s.clone_u_c, evals=s.evals, unique=s.unique_evals,
                                    theta=None if s.best_theta is None else s.best_theta.tolist())
                            for r, s in self.runs.items()},
                    n=self.n, evals=self.evals, seed=self.seed, elapsed=self.elapsed)


def _search_task(args):
    target, role, config, n, evals, seed = args
    return family_search(target, role, config, n, evals, seed)


def dev_challenger(target_spec: StrategySpec, config: EnvConfig | None = None, n: int = 2000, evals: int | None = None,
                   budget_games: int | None = None, seed: int | None = None, reeval_n: int = 20000,
                   processes: int = 1, name: str | None = None) -> ChallengerResult:
    """O_dev (protocol 6.5; spec section 3): one family-search run per role, ``evals`` evaluations
    at ``n`` matches each (default 1,000, or ``budget_games / (2 n)``), the leader's clone always
    in the set; the per-role winners are combined (RoleSplit) and re-evaluated on a fresh seed at
    ``reeval_n`` = 20,000. ``processes >= 2`` runs the two roles in parallel (fork), falling back
    to serial if the target cannot be sent to a worker."""
    t0 = time.perf_counter()
    config = E0 if config is None else config
    seed = DEFAULT_SEED if seed is None else int(seed)
    if evals is None:
        evals = int(budget_games // (2 * n)) if budget_games else 1000
    tasks = [(target_spec, role, config, n, evals, _derive(seed, 10 + i)) for i, role in enumerate(ROLES)]
    out = None
    if processes and processes >= 2:
        try:
            import multiprocessing as mp
            with mp.get_context("fork").Pool(2) as pool:
                out = pool.map(_search_task, tasks)
        except Exception:  # noqa: BLE001 - unpicklable target or no fork: run serially
            out = None
    if out is None:
        out = [_search_task(t) for t in tasks]
    runs = dict(zip(ROLES, out))
    nm = name or f"odev_vs_{target_spec.name}"
    spec = role_split_spec(runs[SELLER].spec(target_spec, nm + "/seller"), runs[BUYER].spec(target_spec, nm + "/buyer"),
                           nm)
    fresh = pair_stats(spec, target_spec, config, reeval_n, _derive(seed, 3))
    return ChallengerResult(spec=spec, runs=runs, fresh=fresh, config=config, n=int(n), evals=int(evals),
                            seed=int(seed), elapsed=time.perf_counter() - t0)
