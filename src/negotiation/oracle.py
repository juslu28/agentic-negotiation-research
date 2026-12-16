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

import copy
import dataclasses
import functools
import math
import time
import warnings
from dataclasses import dataclass, field

import numpy as np

from .core import (ACCEPT, BUYER, CLAIM_LIMIT, CLAIM_OUTSIDE, N_CLAIMS, NO_PRICE, OFFER, SELLER, WALK, EnvConfig,
                   GameStart, MatchInfo, Strategy, StrategySpec, TurnObs)
from .engine import play_matches
from .exact import SeesConfig
from .parametric import DIM, THEORY_PARAMS, ParametricDelegate, ParametricParams, decode, encode
from .strategy_utils import make_actions, reservation_price, role_sign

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
    # Iteration 2 (oracle_lite): the searched family (None: the 26-parameter family of iteration 1) and
    # whether a deadline stopped the run before its budget was spent.
    family: object = None
    stopped: bool = False

    def spec(self, target: StrategySpec, name: str | None = None) -> StrategySpec:
        if self.best_is_clone:
            return clone_spec(target, name)
        if self.family is not None:
            return self.family.spec(self.best_theta, name)
        return family_spec(self.best_theta, name)

    def __repr__(self) -> str:
        return (f"SearchRun(role={self.role}, best_u_c={self.best_u_c:.4f}, best_u_d={self.best_u_d:.4f}, "
                f"clone={self.best_is_clone}, evals={self.evals}, n={self.n})")


def family_search(target: StrategySpec, role: str, config: EnvConfig = E0, n: int = 2000, evals: int = 1000,
                  seed: int = 0, frac_random: float = FRAC_RANDOM, anchors: bool = True, sigma0: float = SIGMA0,
                  include_clone: bool = True, top_k: int = 5, progress=None, family=None,
                  deadline: float | None = None) -> SearchRun:
    """One independent CMA-ES plus random-search run maximizing U_role(c; d) (spec section 2).

    Budget ``evals`` single-role evaluations (n matches each, one engine seed for all: CRN). The
    clone costs 1, the anchors 8 and uniform draws fill ``frac_random`` of the budget; CMA-ES
    (sigma0 = 0.3, mean = the best family point so far) gets the rest and restarts from the k-th
    best distinct point (k = 2, 3, ...) when sigma * max(D) < 1e-4. Every proposal counts, also
    a repeat served from the cache. Ranking: higher u_c, ties toward lower u_d.

    Iteration 2 additions (both default to iteration 1's behaviour, which they leave unchanged):
    ``family`` searches another family on the unit cube: an object with ``dim``, ``key(theta)`` (a
    hashable key of the decoded point, for the cache), ``spec(theta, name=None)`` and ``anchors()``
    (see :class:`negotiation.attackers.AttackerFamily`). ``deadline`` (a ``time.perf_counter()``
    value) stops the run early; the result then has ``stopped = True``.
    """
    t0 = time.perf_counter()
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}")
    if family is None:
        dim, make_spec = DIM, family_spec
        key_of = lambda clipped: tuple(sorted(decode(clipped).as_dict().items()))   # noqa: E731
        anchor_list = anchor_points
    else:
        dim, make_spec, key_of, anchor_list = int(family.dim), family.spec, family.key, family.anchors
    evals = int(evals)
    eval_seed = _derive(seed, 1)
    rng = np.random.default_rng(_derive(seed, 2))
    cache, seen = {}, {}
    tr_phase, tr_u, tr_d, tr_best, tr_theta = [], [], [], [], []
    best = None                                    # (u_c, u_d, theta or None)
    calls = 0
    stopped = False

    def late() -> bool:
        nonlocal stopped
        if deadline is not None and time.perf_counter() > deadline:
            stopped = True
        return stopped

    def record(phase, theta, u_c, u_d):
        nonlocal best
        if best is None or _better((u_c, u_d), best[:2]):
            best = (u_c, u_d, theta)
        tr_phase.append(phase)
        tr_u.append(u_c)
        tr_d.append(u_d)
        tr_best.append(best[0])
        tr_theta.append(np.full(dim, np.nan) if theta is None else theta)
        if progress is not None:
            progress(len(tr_u), best)

    def run(theta, phase):
        nonlocal calls
        clipped = np.clip(np.asarray(theta, dtype=np.float64), 0.0, 1.0)
        key = key_of(clipped)
        hit = cache.get(key)
        if hit is None:
            calls += 1
            rs = role_stats(make_spec(clipped), target, role, config, n, eval_seed)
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
    pts = anchor_list() if anchors else []
    for k in range(n_rand):
        if tr_u and late():
            break
        run(pts[k] if k < len(pts) else rng.random(dim), "anchor" if k < len(pts) else "random")

    restart = 0
    while len(tr_u) < evals and not stopped:
        ranked = sorted(seen.values(), key=lambda s: (-s[1], s[2]))
        x0 = ranked[restart][0] if restart < len(ranked) else rng.random(dim)
        es = CMAES(x0, sigma0, _derive(seed, 100 + restart))
        while len(tr_u) < evals:
            X = es.ask()
            k = min(es.lam, evals - len(tr_u))
            f = np.full(es.lam, -np.inf)
            tie = np.full(es.lam, np.inf)
            for j in range(k):
                if tr_u and late():
                    break
                u_c, u_d = run(X[j], f"cma{restart}")
                out = X[j] - np.clip(X[j], 0.0, 1.0)
                f[j] = u_c - PENALTY * float(out @ out)
                tie[j] = u_d
            if stopped or k < es.lam:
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
                     trace=trace, top=top, elapsed=time.perf_counter() - t0, family=family, stopped=stopped)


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


# ===========================================================================
# Part 2: white-box menu attacker (spec section 4)
# ===========================================================================
INVALID = 3                      # coerced kind of an invalid action
P_FILTER_STOCH = 64              # posterior-filter particles per type (stochastic d)
P_MENU_STOCH = 4                 # menu-table particles per type (stochastic d)
TOL0, TOL_MAX = 0, 128           # particle-filter matching tolerance: exact, then 1, 2, 4, ... on collapse
CHUNK_ENTRIES = 200_000          # shadow entries per replay chunk
SIM_CHUNK = 60_000               # menu-simulation entries per engine call
DET_PROBE_N = 256                # matches per determinism-test pairing
_TIE_V = 1e-9


def _ints(x, m):
    if x is None:
        return np.zeros(m, np.int64), np.zeros(m, bool)
    a = np.asarray(x)
    if a.ndim == 0:
        a = np.broadcast_to(a, (m,))
    f = a.astype(np.float64)
    bad = ~np.isfinite(f) | (np.floor(f) != f)
    return np.where(bad, 0, f).astype(np.int64), bad


def _coerce(acts, m: int, t: int, cfg: EnvConfig):
    """(kind, price, claim, claim_value) int64 [m] as the engine would record them; any invalid
    action gets kind INVALID."""
    kind, kb = _ints(acts.kind, m)
    price, pb = _ints(acts.price, m)
    claim, cb = _ints(getattr(acts, "claim", None), m)
    cval, vb = _ints(getattr(acts, "claim_value", None), m)
    bad = kb | ~np.isin(kind, (OFFER, ACCEPT, WALK))
    if t == 0:
        bad |= kind == ACCEPT
    if t == cfg.T:
        bad |= kind == OFFER
    off = kind == OFFER
    obad = pb | (price < cfg.price_min) | (price > cfg.price_max) | cb | (claim < 0) | (claim >= N_CLAIMS)
    if not cfg.claims_enabled:
        obad |= claim != 0
    valued = (claim == CLAIM_OUTSIDE) | (claim == CLAIM_LIMIT)
    obad |= valued & (vb | (cval < cfg.price_min) | (cval > cfg.price_max))
    bad |= off & obad
    kind = np.where(bad, INVALID, kind)
    off = kind == OFFER
    return kind, np.where(off, price, NO_PRICE), np.where(off, claim, 0), np.where(off & valued, cval, 0)


def _obs(t: int, game_index: int, T: int, offers, claims, cvals, active=None) -> TurnObs:
    """The engine's observation at turn t for histories ``offers`` (columns >= t are blanked)."""
    m = offers.shape[0]
    off = offers.copy()
    off[:, t:] = NO_PRICE
    cl = claims.copy()
    cl[:, t:] = 0
    cv = cvals.copy()
    cv[:, t:] = 0
    act = np.ones(m, bool) if active is None else active.copy()
    stand = offers[:, t - 1].copy() if t >= 1 else np.full(m, NO_PRICE, np.int64)
    own = offers[:, t - 2].copy() if t >= 2 else np.full(m, NO_PRICE, np.int64)
    stand[~act] = NO_PRICE
    own[~act] = NO_PRICE
    return TurnObs(t=t, game_index=game_index, final_response=(t == T), active=act, standing=stand, own_last=own,
                   offers=off, claims=cl, claim_values=cv)


def _replay(d_spec: StrategySpec, d_role: str, cfg: EnvConfig, values, offers, claims, cvals, upto: int,
            seed: int, game_index: int = 0):
    """A fresh instance of d (batch len(values)) fed its own turns s < upto of the given histories.
    Returns (instance, coerced action at its last fed turn or None)."""
    m = len(values)
    inst = d_spec.build()
    inst.reset_match(MatchInfo(d_role, m, cfg, np.random.default_rng(seed)))
    inst.start_game(GameStart(game_index, np.asarray(values, dtype=np.float64).copy()))
    last = None
    for s in range(0 if d_role == SELLER else 1, upto, 2):
        last = _coerce(inst.act(_obs(s, game_index, cfg.T, offers, claims, cvals)), m, s, cfg)
    return inst, last


def _probe(inst, t: int, cfg: EnvConfig, offers, claims, cvals, x, game_index: int = 0):
    """d's coerced action at turn t (from a copy of ``inst``) after the attacker offered x at t - 1."""
    sh = copy.deepcopy(inst)
    off = offers.copy()
    off[:, t - 1] = x
    cl = claims.copy()
    cl[:, t - 1] = 0
    cv = cvals.copy()
    cv[:, t - 1] = 0
    return _coerce(sh.act(_obs(t, game_index, cfg.T, off, cl, cv)), off.shape[0], t, cfg)


def _bisect_threshold(inst, t: int, cfg: EnvConfig, offers, claims, cvals, d_role: str) -> np.ndarray:
    """d's acceptance threshold at turn t for the attacker's offer at t - 1, assuming monotone acceptance
    (8 probes). d seller: the lowest accepted price (price_max + 1 if none); d buyer: the highest accepted
    price (price_min - 1 if none)."""
    m = offers.shape[0]
    lo_p, hi_p = cfg.price_min, cfg.price_max
    seller = d_role == SELLER
    first = np.full(m, hi_p if seller else lo_p, np.int64)
    ok = _probe(inst, t, cfg, offers, claims, cvals, first)[0] == ACCEPT
    lo = np.full(m, lo_p, np.int64)
    hi = np.full(m, hi_p, np.int64)
    for _ in range(int(math.ceil(math.log2(hi_p - lo_p + 1)))):
        mid = (lo + hi) // 2 if seller else (lo + hi + 1) // 2
        acc = _probe(inst, t, cfg, offers, claims, cvals, mid)[0] == ACCEPT
        if seller:
            hi = np.where(acc, mid, hi)
            lo = np.where(acc, lo, mid + 1)
        else:
            lo = np.where(acc, mid, lo)
            hi = np.where(acc, hi, mid - 1)
    th = lo if seller else hi
    return np.where(ok, th, hi_p + 1 if seller else lo_p - 1)


class _RngOverride(Strategy):
    """Wrapper that gives ``inner`` a fixed rng stream (determinism test)."""

    def __init__(self, inner, seed: int):
        self.inner, self.seed = inner, int(seed)
        self.name = str(getattr(inner, "name", "d"))

    def reset_match(self, info) -> None:
        super().reset_match(info)
        self.inner.reset_match(MatchInfo(info.role, info.n, info.config, np.random.default_rng(self.seed)))

    def start_game(self, start) -> None:
        self.inner.start_game(start)

    def act(self, obs):
        return self.inner.act(obs)

    def end_game(self, end) -> None:
        self.inner.end_game(end)


def is_deterministic(d_spec: StrategySpec, d_role: str, cfg: EnvConfig, n: int = DET_PROBE_N) -> bool:
    """Spec 4.1: d's action logs against three probes are identical under two different rng streams."""
    from .firewall import ProbeConcession, ProbeHardliner, ProbeRandomized
    cfg1 = dataclasses.replace(cfg, K=1)
    for make in (lambda: ProbeConcession(0.2), ProbeRandomized, ProbeHardliner):
        logs = []
        for rs in (11, 12):
            d, o = _RngOverride(d_spec.build(), rs), make()
            r = (play_matches(d, o, cfg1, n, 7, record=True) if d_role == SELLER
                 else play_matches(o, d, cfg1, n, 7, record=True))
            lg = r.seller_log if d_role == SELLER else r.buyer_log
            logs.append((lg.kind.copy(), lg.price.copy()))
        if not (np.array_equal(logs[0][0], logs[1][0]) and np.array_equal(logs[0][1], logs[1][1])):
            return False
    return True


class _Scripted(Strategy):
    """Menu simulation of HOLD / COMMIT(p, tau): per entry, offers ``hold`` before turn ``start`` and
    ``price`` from then on; never accepts; walks at the seller's final response (the attacker's accept
    decision there is applied analytically)."""

    name = "menu_scripted"

    def __init__(self, price, start, hold: int):
        self.price = np.asarray(price, np.int64)
        self.start = np.asarray(start, np.int64)
        self.hold = int(hold)

    def act(self, obs):
        if obs.final_response:
            return make_actions(np.zeros(self.n, np.int64), walk=np.ones(self.n, bool))
        return make_actions(np.where(obs.t >= self.start, self.price, self.hold))


def _simulate(make_att, d_spec: StrategySpec, att_role: str, cfg: EnvConfig, att_values, d_values,
              seed: int) -> dict:
    """Play menu paths with breakdowns off (both sides see the true config). ``make_att(lo, hi)`` builds
    the attacker for entries lo:hi. Returns per-entry public offers, claims, deal, price and end turn."""
    m = len(d_values)
    cfg1 = dataclasses.replace(cfg, K=1)
    eng = dataclasses.replace(cfg1, q=0.0)
    out = {k: [] for k in ("offers", "claims", "cvals", "deal", "price", "end_turn")}
    for c, lo in enumerate(range(0, m, SIM_CHUNK)):
        hi = min(m, lo + SIM_CHUNK)
        a = SeesConfig(make_att(lo, hi), cfg1)
        b = SeesConfig(d_spec.build(), cfg1)
        av = np.asarray(att_values[lo:hi], np.float64)[:, None]
        dv = np.asarray(d_values[lo:hi], np.float64)[:, None]
        sd = _derive(seed, c)
        r = (play_matches(a, b, eng, hi - lo, sd, record=True, seller_values=av, buyer_values=dv)
             if att_role == SELLER else
             play_matches(b, a, eng, hi - lo, sd, record=True, seller_values=dv, buyer_values=av))
        out["offers"].append(r.offers[:, 0])
        out["claims"].append(r.claims[:, 0])
        out["cvals"].append(r.claim_values[:, 0])
        out["deal"].append(r.deal[:, 0])
        out["price"].append(r.price[:, 0])
        out["end_turn"].append(r.end_turn[:, 0])
    return {k: np.concatenate(v) for k, v in out.items()}


def _grid_prior(grid):
    pts, counts = np.unique(np.asarray(grid, dtype=np.float64), return_counts=True)
    return pts, counts / counts.sum()


def ordered_prior_rows(types, prior, own, att_role: str) -> np.ndarray:
    """[U, G] the ORDERED prior of E2 (value_mode "ordered"): given the attacker's own value, d's value is
    uniform on the grid points beyond it, above it if the attacker sells and below it if the attacker buys
    (the buyer always holds the higher of two distinct grid points). ``prior`` is the grid prior of d's
    types (uniform on the E2 grid). An own value with no grid point beyond it (impossible in E2) keeps the
    grid prior."""
    types = np.asarray(types, np.float64)
    own = np.asarray(own, np.float64)
    beyond = (types[None, :] > own[:, None]) if att_role == SELLER else (types[None, :] < own[:, None])
    w = beyond * np.asarray(prior, np.float64)[None, :]
    s = w.sum(axis=1, keepdims=True)
    return np.where(s > 0, w / np.where(s > 0, s, 1.0), np.asarray(prior, np.float64)[None, :])


def _is_ordered(cfg: EnvConfig) -> bool:
    return getattr(cfg, "value_mode", "independent") == "ordered"


def _s_own(paths: dict, own_turns) -> np.ndarray:
    """[m, n_own] d's standing offer at each own turn (NO_PRICE where the path is not alive there)."""
    off, end = paths["offers"], paths["end_turn"]
    out = np.full((off.shape[0], len(own_turns)), NO_PRICE, np.int64)
    for k, tp in enumerate(own_turns):
        if tp >= 1:
            out[:, k] = np.where(end >= tp, off[:, tp - 1], NO_PRICE)
    return out


def _class_ids(*cols) -> np.ndarray:
    return np.unique(np.column_stack(cols), axis=0, return_inverse=True)[1].ravel()


@dataclass
class _Tables:
    """Menu tables of one attacker role and config (spec 4.1-4.3)."""

    att_role: str
    d_role: str
    cfg: EnvConfig
    det: bool
    P_m: int
    P_f: int
    types: np.ndarray
    prior: np.ndarray
    own: np.ndarray
    sign: int
    H: int
    L: int
    own_turns: np.ndarray        # own decision turns (seller: including the final response T)
    offer_turns: np.ndarray
    prices: np.ndarray
    vi: dict                     # HOLD + COMMIT(p, tau) paths, entries (policy k, type g, particle j)
    vi_price: np.ndarray         # [K]
    vi_start: np.ndarray         # [K] (HOLD: T + 1)
    hold_tioli: np.ndarray | None   # [E, U] buyer HOLD-composite terminal payoff (undiscounted), NaN if not alive at L
    root_names: list
    roots: list                  # per root policy: paths dict with s_own, own index, comp arrays
    build_seconds: float = 0.0
    # Iteration 2 (value_mode "ordered", E2): [U, G] prior over d's type for each own value. None in the
    # independent mode of iteration 1, where every own value has the grid prior ``prior``.
    prior_rows: np.ndarray | None = None

    @property
    def G(self) -> int:
        return self.types.size

    @property
    def E(self) -> int:
        return self.types.size * self.P_m

    def commit_index(self, price, tau) -> np.ndarray:
        i = np.searchsorted(self.offer_turns, tau)
        return 1 + i * self.prices.size + (np.asarray(price) - self.cfg.price_min)


def _build_tables(target: StrategySpec, root_specs, att_role: str, cfg: EnvConfig, det: bool, mult: int,
                  seed: int) -> _Tables:
    t0 = time.perf_counter()
    cfg1 = dataclasses.replace(cfg, K=1)
    T = cfg.T
    d_role = _other(att_role)
    sign = role_sign(att_role)
    H = cfg.price_max if sign > 0 else cfg.price_min
    types, prior = _grid_prior(cfg.cost_grid if d_role == SELLER else cfg.value_grid)
    own, _ = _grid_prior(cfg.cost_grid if att_role == SELLER else cfg.value_grid)
    # E2 (value_mode "ordered"): d's prior depends on the attacker's own value (iteration 1: None)
    prior_rows = ordered_prior_rows(types, prior, own, att_role) if _is_ordered(cfg) else None
    P_m = 1 if det else P_MENU_STOCH * mult
    P_f = 1 if det else P_FILTER_STOCH * mult
    offer_turns = np.arange(0 if att_role == SELLER else 1, T, 2)
    own_turns = np.append(offer_turns, T) if att_role == SELLER else offer_turns.copy()
    L = int(offer_turns[-1])
    prices = np.arange(cfg.price_min, cfg.price_max + 1)
    G, P = types.size, prices.size
    E = G * P_m
    vi_price = np.concatenate([[H], np.tile(prices, offer_turns.size)])
    vi_start = np.concatenate([[T + 1], np.repeat(offer_turns, P)])
    K = vi_price.size
    d_vals = np.repeat(types, P_m)
    ent_price, ent_start = np.repeat(vi_price, E), np.repeat(vi_start, E)
    vi = _simulate(lambda lo, hi: _Scripted(ent_price[lo:hi], ent_start[lo:hi], H), target, att_role, cfg1,
                   np.full(K * E, own[0]), np.tile(d_vals, K), _derive(seed, 1))
    vi["s_own"] = _s_own(vi, own_turns)
    # HOLD composite (buyer): posterior-optimal take-it-or-leave-it at L = T - 1, from COMMIT(p, L) paths
    hold_tioli = None
    if att_role == BUYER:
        kL = 1 + (offer_turns.size - 1) * P + np.arange(P)                       # COMMIT(p, L) policies
        idx = kL[None, :] * E + np.arange(E)[:, None]                              # [E, P]
        acc = (vi["deal"][idx] & (vi["end_turn"][idx] == T)).astype(np.float64)  # d accepts p at T
        alive = vi["end_turn"][:E] >= L
        cls = (_class_ids(vi["offers"][:E, :L]) if det else np.repeat(np.arange(G), P_m))
        wgt = np.repeat(prior, P_m) / P_m
        nC = cls.max() + 1
        A = np.zeros((nC, P))
        np.add.at(A, cls[alive], wgt[alive, None] * acc[alive])
        if prior_rows is not None:
            # ordered prior: the class weights depend on the own value (types beyond it only)
            onehot = np.zeros((nC, E))
            onehot[cls[alive], np.flatnonzero(alive)] = 1.0
            wrows = np.repeat(prior_rows, P_m, axis=1) / P_m                      # [U, E]
        hold_tioli = np.full((E, own.size), np.nan)
        for oi, o in enumerate(own):
            if prior_rows is not None:
                A = onehot @ (wrows[oi][:, None] * acc)
            sc = A * (o - prices[None, :])
            sc[:, prices > math.floor(o)] = -np.inf
            pst = prices[np.argmax(sc, axis=1)]                                    # ties -> lower price
            pe = pst[cls]
            a_e = acc[np.arange(E), pe - cfg.price_min]
            hold_tioli[:, oi] = np.where(alive, a_e * (o - pe), np.nan)
    # root policies, simulated per (own value, type, particle)
    roots = []
    for r, spec in enumerate(root_specs):
        m = own.size * E
        rp = _simulate(lambda lo, hi, spec=spec: spec.build(), target, att_role, cfg1, np.repeat(own, E),
                       np.tile(d_vals, own.size), _derive(seed, 100 + r))
        rp["s_own"] = _s_own(rp, own_turns)
        rp["oi"] = np.repeat(np.arange(own.size), E)
        rp["g"] = np.tile(np.repeat(np.arange(G), P_m), own.size)
        alive = rp["end_turn"] >= L
        rp["alive_L"] = alive
        ix = np.flatnonzero(alive)
        comp = np.full(m, np.nan)
        if att_role != BUYER:
            # Deviation 5: initialized for every seller attacker, also when no root path is alive at L
            # (e.g. a target that never trades); previously only set inside the branch below.
            rp["comp_kind"] = np.full(m, INVALID)
            rp["comp_price"] = np.full(m, NO_PRICE)
        if ix.size:
            # d's decision after the attacker's last offer turn L, from a replay of d on the recorded path
            inst, _ = _replay(target, d_role, cfg1, np.tile(d_vals, own.size)[ix], rp["offers"][ix],
                              rp["claims"][ix], rp["cvals"][ix], L, _derive(seed, 200 + r))
            if att_role == BUYER:
                th = _bisect_threshold(inst, L + 1, cfg1, rp["offers"][ix], rp["claims"][ix], rp["cvals"][ix], d_role)
                o_e = own[rp["oi"][ix]]
                cls = (_class_ids(rp["oi"][ix], rp["offers"][ix, :L]) if det else _class_ids(rp["oi"][ix], rp["g"][ix]))
                wgt = prior[rp["g"][ix]] / P_m
                if prior_rows is not None:                                # ordered prior (E2)
                    wgt = prior_rows[rp["oi"][ix], rp["g"][ix]] / P_m
                nC = cls.max() + 1
                best = np.full(nC, -np.inf)
                pst = np.full(nC, cfg.price_min)
                o_c = np.zeros(nC)
                o_c[cls] = o_e
                for p in prices:                                          # ascending: ties -> lower price
                    sc = np.bincount(cls, weights=wgt * (th <= p), minlength=nC) * (o_c - p)
                    sc[p > np.floor(o_c)] = -np.inf
                    up = sc > best + 1e-12
                    best = np.where(up, sc, best)
                    pst = np.where(up, p, pst)
                pe = pst[cls]
                comp[ix] = np.where((th <= pe) & np.isfinite(best[cls]), o_e - pe, 0.0)
            else:
                k, pr, _, _ = _probe(inst, L + 1, cfg1, rp["offers"][ix], rp["claims"][ix], rp["cvals"][ix],
                                     np.full(ix.size, H, np.int64))
                rp["comp_kind"][ix] = k
                rp["comp_price"][ix] = pr
        rp["comp"] = comp
        for key in ("offers", "claims", "cvals"):
            rp.pop(key)
        roots.append(rp)
    for key in ("claims", "cvals"):
        vi.pop(key)
    return _Tables(att_role=att_role, d_role=d_role, cfg=cfg1, det=det, P_m=P_m, P_f=P_f, types=types,
                   prior=prior, own=own, sign=sign, H=H, L=L, own_turns=own_turns, offer_turns=offer_turns,
                   prices=prices, vi=vi, vi_price=vi_price, vi_start=vi_start, hold_tioli=hold_tioli,
                   root_names=[s.name for s in root_specs], roots=roots, build_seconds=time.perf_counter() - t0,
                   prior_rows=prior_rows)


def _path_values(tab: _Tables, paths: dict, sel, t: int, own, comp: str | None = None) -> np.ndarray:
    """Spec 4.3: per-entry values from own turn t (entries ``sel``; own values broadcast against
    [m, 1]). ``comp``: None (the policy itself), "hold" (buyer HOLD composite) or "root"."""
    q, sg, T, L = tab.cfg.q, tab.sign, tab.cfg.T, tab.L
    base = max(t, 1)
    end = paths["end_turn"][sel]
    alive = end >= t
    aliveL = end >= L
    disc = lambda tp: (1.0 - q) ** (np.asarray(tp, np.float64) - base)      # noqa: E731
    val = np.where((paths["deal"][sel] & alive)[:, None],
                   disc(end)[:, None] * sg * (paths["price"][sel][:, None] - own), 0.0)
    if comp is not None:
        val = np.where(aliveL[:, None], 0.0, val)                            # the composite replaces pi from L on
    s_own = paths["s_own"][sel]
    for k, tp in enumerate(tab.own_turns):
        if tp < t + 2 or (comp is not None and tp > L):
            continue
        sp = s_own[:, k]
        ok = (sp != NO_PRICE)[:, None]
        val = np.maximum(val, np.where(ok, disc(tp) * sg * (sp[:, None] - own), 0.0))
    if comp == "hold":
        tv = disc(T) * tab.hold_tioli[sel]
        val = np.where(aliveL[:, None], np.maximum(val, np.nan_to_num(tv)), val)
    elif comp == "root":
        if tab.att_role == BUYER:
            tv = disc(T) * paths["comp"][sel][:, None]
        else:
            kk, pp = paths["comp_kind"][sel][:, None], paths["comp_price"][sel][:, None]
            tv = np.where(kk == ACCEPT, disc(T - 1) * (tab.H - own),
                          np.where(kk == OFFER, disc(T) * np.maximum(pp - own, 0.0), 0.0))
        val = np.where(aliveL[:, None], np.maximum(val, np.nan_to_num(tv)), val)
    val = np.maximum(val, 0.0)
    return np.where(alive[:, None], val, np.nan)


def _type_mean(val: np.ndarray, G: int, P: int) -> np.ndarray:
    """[groups * G * P, U] -> [groups, G, U]: mean over each type's particles alive (NaN -> 0)."""
    v = val.reshape(-1, G, P, val.shape[-1])
    if P == 1:
        return np.nan_to_num(v[:, :, 0], nan=0.0, neginf=-np.inf)
    cnt = np.sum(~np.isnan(v), axis=2)
    s = np.nansum(v, axis=2)
    return np.where(cnt > 0, s / np.maximum(cnt, 1), 0.0)


def _vi_values(tab: _Tables, t: int, ks) -> np.ndarray:
    """[len(ks), G, U] per-type values of HOLD / COMMIT policies ``ks`` from own turn t (-1e9 where the
    commit price is not IR for the own value)."""
    ks = np.asarray(ks, np.int64)
    E, G, P_m = tab.E, tab.G, tab.P_m
    own = tab.own[None, :]
    out = np.empty((ks.size, G, tab.own.size))
    for a in range(0, ks.size, 32):
        kk = ks[a:a + 32]
        sel = (kk[:, None] * E + np.arange(E)[None, :]).ravel()
        out[a:a + kk.size] = _type_mean(_path_values(tab, tab.vi, sel, t, own), G, P_m)
    ir = tab.sign * (tab.vi_price[ks][:, None] - tab.own[None, :]) >= 0                 # [k, U]
    return np.where(ir[:, None, :], out, -1e9)


def _accept_next_values(tab: _Tables, t: int) -> np.ndarray:
    """[G, U]: hold until own turn t + 2, then accept d's standing offer iff profitable (else the HOLD
    path's outcome if it ended before t + 2)."""
    q, sg, E = tab.cfg.q, tab.sign, tab.E
    tp = t + 2
    own = tab.own[None, :]
    end = tab.vi["end_turn"][:E]
    alive = end >= t
    base = max(t, 1)
    k = int(np.searchsorted(tab.own_turns, tp))
    sp = tab.vi["s_own"][:E, k] if k < tab.own_turns.size and tab.own_turns[k] == tp else np.full(E, NO_PRICE)
    acc = (1.0 - q) ** (tp - base) * sg * (sp[:, None] - own)
    dealv = np.where(tab.vi["deal"][:E, None], (1.0 - q) ** (end[:, None] - base) * sg * (tab.vi["price"][:E, None] - own), 0.0)
    v = np.where((end >= tp)[:, None] & (sp != NO_PRICE)[:, None], np.maximum(acc, 0.0), np.maximum(dealv, 0.0))
    return _type_mean(np.where(alive[:, None], v, np.nan), tab.G, tab.P_m)[0]


def _turn_tables(tab: _Tables, t: int) -> dict:
    """Cached per-turn values (spec 4.4): COMMIT(., t); the continuation set of H (HOLD, HOLD composite,
    COMMIT(., t + 2), accept at t + 2) with the classes of d's move at t + 1 on the HOLD path
    (deterministic d); the root policies (plain and composite)."""
    cache = tab.__dict__.setdefault("_turn_cache", {})
    if t not in cache:
        kt = tab.commit_index(tab.prices, t) if t in tab.offer_turns else np.zeros(0, np.int64)
        nxt = t + 2
        kn = tab.commit_index(tab.prices, nxt) if nxt in tab.offer_turns else np.zeros(0, np.int64)
        V = _vi_values(tab, t, np.concatenate([[0], kt, kn]))
        hc = _hold_comp_values(tab, t)
        Hset = np.concatenate([V[:1], V[1 + kt.size:], _accept_next_values(tab, t)[None]]
                              + ([hc[None]] if hc is not None else []), axis=0)
        hclass = None
        if tab.det and t + 1 <= tab.cfg.T:
            E = tab.E
            end = tab.vi["end_turn"][:E]
            mv = np.where(end > t + 1, tab.vi["offers"][:E, min(t + 1, tab.cfg.T - 1)],
                          np.where(tab.vi["deal"][:E] & (end == t + 1), -1, -2))
            mv = np.where(end < t + 1, -3, mv)
            hclass = np.unique(mv, return_inverse=True)[1].ravel()
        cache[t] = dict(now=V[1:1 + kt.size], hset=Hset, hclass=hclass,
                        root=_root_values(tab, t, False) if tab.roots else None,
                        rootc=_root_values(tab, t, True) if tab.roots else None)
    return cache[t]


def _class_max_value(W: np.ndarray, V: np.ndarray, cls) -> np.ndarray:
    """sum over classes c of max_k sum_{g in c} W[:, g] V[k, g]: the continuation is chosen after d's next
    move reveals the class (one-step information value). ``cls`` None: a single class."""
    if cls is None:
        return (W @ V.T).max(axis=1)
    out = np.zeros(W.shape[0])
    for c in range(int(cls.max()) + 1):
        g = cls == c
        out += (W[:, g] @ V[:, g].T).max(axis=1)
    return out


def _hold_comp_values(tab: _Tables, t: int) -> np.ndarray | None:
    if tab.hold_tioli is None:
        return None
    return _type_mean(_path_values(tab, tab.vi, slice(0, tab.E), t, tab.own[None, :], comp="hold"), tab.G,
                      tab.P_m)[0]


def _root_values(tab: _Tables, t: int, comp: bool) -> np.ndarray:
    """[R, G, U] per-type values of the root policies (or their composites) from own turn t."""
    out = np.zeros((len(tab.roots), tab.G, tab.own.size))
    for r, rp in enumerate(tab.roots):
        own = tab.own[rp["oi"]][:, None]
        v = _path_values(tab, rp, slice(None), t, own, comp="root" if comp else None)[:, 0]
        v3 = v.reshape(tab.own.size, tab.G, tab.P_m).transpose(1, 2, 0).reshape(tab.G * tab.P_m, tab.own.size)
        out[r] = _type_mean(v3, tab.G, tab.P_m)[0]
    return out


def default_roots(target: StrategySpec) -> list:
    """Root policies of the menu (spec 4.2 c, without the family winners): d's clone and every F member."""
    from .pools import dev_pool
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        specs, _ = dev_pool()
    return [clone_spec(target)] + list(specs)


class _Design:
    """Design-time state shared by every instance of one white-box attacker (tables cached per role
    and config; posterior statistics accumulated over all matches)."""

    def __init__(self, target: StrategySpec, root_specs, mult: int = 1, seed: int = DEFAULT_SEED,
                 deterministic: bool | None = None, extra: dict | None = None):
        self.target = target
        self.root_specs = list(root_specs)
        self.extra = {SELLER: [], BUYER: []} if extra is None else {r: list(extra.get(r, [])) for r in ROLES}
        self.mult = int(mult)
        self.seed = int(seed)
        self.det_override = deterministic
        self.cache, self.det_cache = {}, {}
        self.stats = dict(updates=0, offmodel=0, soft=0, hard=0)

    @staticmethod
    def _key(cfg: EnvConfig) -> tuple:
        return (cfg.T, float(cfg.q), cfg.price_min, cfg.price_max, bool(cfg.claims_enabled),
                tuple(cfg.seller_cost_grid), tuple(cfg.buyer_value_grid),
                getattr(cfg, "value_mode", "independent"))

    def deterministic(self, d_role: str, cfg: EnvConfig) -> bool:
        if self.det_override is not None:
            return bool(self.det_override)
        key = (d_role,) + self._key(cfg)
        if key not in self.det_cache:
            self.det_cache[key] = is_deterministic(self.target, d_role, cfg)
        return self.det_cache[key]

    def roots(self, att_role: str) -> list:
        return self.root_specs + self.extra[att_role]

    def tables(self, att_role: str, cfg: EnvConfig) -> _Tables:
        key = (att_role,) + self._key(cfg)
        if key not in self.cache:
            det = self.deterministic(_other(att_role), cfg)
            self.cache[key] = _build_tables(self.target, self.roots(att_role), att_role, cfg, det, self.mult,
                                            _derive(self.seed, 7))
        return self.cache[key]


class WhiteBoxAttacker(Strategy):
    """White-box menu attacker (spec section 4). At run time it sees only public moves."""

    name = "whitebox_menu"

    def __init__(self, design: _Design):
        self.design = design

    # -- lifecycle -------------------------------------------------------------
    def reset_match(self, info) -> None:
        super().reset_match(info)
        self.tab = self.design.tables(self.role, self.config)
        roots = self.design.roots(self.role)
        seeds = np.random.SeedSequence([int(self.rng.integers(2 ** 62)), 7]).spawn(len(roots) + 1)
        self._shadow_seed = int(seeds[0].generate_state(1)[0])
        self.live = []
        for spec, sq in zip(roots, seeds[1:]):
            inst = spec.build()
            inst.reset_match(MatchInfo(self.role, self.n, self.config, np.random.default_rng(sq)))
            self.live.append(inst)

    def start_game(self, start) -> None:
        super().start_game(start)
        for inst in self.live:
            inst.start_game(start)
        tab, n, cfg = self.tab, self.n, self.config
        self.w = np.tile(tab.prior, (n, 1))
        self.oi = np.abs(tab.own[None, :] - self.value[:, None]).argmin(axis=1)
        if tab.prior_rows is not None:            # E2: d's value lies beyond the own value (ordered prior)
            self.w = tab.prior_rows[self.oi].copy()
        self.res = reservation_price(self.role, self.value)
        self.hopeless = (self.res > cfg.price_max) if tab.sign > 0 else (self.res < cfg.price_min)
        self.mode = np.zeros(n, np.int64)          # 0 HOLD, 1 COMMIT, 2 FOLLOW
        self.ck = np.zeros(n, np.int64)            # committed HOLD/COMMIT policy index
        self.fr = np.full(n, -1, np.int64)         # followed root policy
        self.fc = np.zeros(n, bool)                # following its composite
        self.plan = np.full(n, tab.H, np.int64)    # current plan price (tie-breaks)
        self.started = False

    def end_game(self, end) -> None:
        for inst in self.live:
            inst.end_game(end)

    # -- posterior (spec 4.4) ------------------------------------------------------
    def _update(self, obs, active):
        tab, cfg, t = self.tab, self.config, obs.t
        rows = np.flatnonzero(active)
        if rows.size == 0:
            return []
        ii, gg = np.nonzero(self.w[rows] > 0)
        P_f = tab.P_f
        mi = np.repeat(rows[ii], P_f)
        ge = np.repeat(gg, P_f)
        m = mi.size
        kind = np.empty(m, np.int64)
        price = np.empty(m, np.int64)
        claim = np.empty(m, np.int64)
        cval = np.empty(m, np.int64)
        chunks = []
        for c, lo in enumerate(range(0, m, CHUNK_ENTRIES)):
            sl = slice(lo, min(m, lo + CHUNK_ENTRIES))
            mm = mi[sl]
            off, cl, cv = obs.offers[mm], obs.claims[mm], obs.claim_values[mm]
            inst, last = _replay(self.design.target, tab.d_role, cfg, tab.types[ge[sl]], off, cl, cv, t,
                                 _derive(self._shadow_seed, 100_000 * obs.game_index + 100 * t + c), obs.game_index)
            kind[sl], price[sl], claim[sl], cval[sl] = last
            if t == tab.L:
                chunks.append((inst, mm, ge[sl], off, cl, cv))
        obs_p = obs.offers[mi, t - 1]
        st = self.design.stats
        st["updates"] += rows.size
        same = kind == OFFER
        if tab.det:
            ok = same & (price == obs_p) & (claim == obs.claims[mi, t - 1].astype(np.int64)) & \
                (cval == obs.claim_values[mi, t - 1])
            lik = ok.astype(np.float64)
        else:
            dist = np.where(same, np.abs(price - obs_p), np.inf)
            row_min = np.full(self.n, np.inf)
            np.minimum.at(row_min, mi, np.where(self.w[mi, ge] > 0, dist, np.inf))
            tol = np.full(self.n, float(TOL0))
            need = row_min > TOL0
            p2 = 2.0 ** np.ceil(np.log2(np.maximum(row_min, 1.0)))
            tol = np.where(need & (row_min <= TOL_MAX), p2, tol)
            tol = np.where(need & (row_min > TOL_MAX), np.inf, tol)                 # kind-only matching
            st["soft"] += int(np.sum(need[rows] & np.isfinite(row_min[rows])))
            lik = (same & (dist <= tol[mi])).astype(np.float64)
        Lm = np.zeros((self.n, tab.G))
        np.add.at(Lm, (mi, ge), lik / P_f)
        new = self.w[rows] * Lm[rows]
        tot = new.sum(axis=1)
        good = tot > 0
        bad = rows[~good]
        if bad.size:
            st["offmodel" if tab.det else "hard"] += int(bad.size)
        self.w[rows[good]] = new[good] / tot[good, None]
        return chunks

    # -- choices -------------------------------------------------------------------
    def _choose(self, rows, acc_val, Qx, plan, extra_val=None, extra_kind=None, extra_price=None):
        """Spec 4.4 choice rule for ``rows``: returns (kind, price, extra index or -1)."""
        prices = self.tab.prices
        m = rows.size
        best = np.maximum(np.maximum(acc_val, Qx.max(axis=1)), 0.0)
        if extra_val is not None and extra_val.shape[1]:
            best = np.maximum(best, extra_val.max(axis=1))
        thr = best - _TIE_V
        kind = np.full(m, WALK, np.int64)
        price = plan.copy()
        ext = np.full(m, -1, np.int64)
        done = acc_val >= thr
        kind[done] = ACCEPT
        pi = np.clip(plan - self.config.price_min, 0, prices.size - 1)
        plan_ok = ~done & (Qx[np.arange(m), pi] >= thr)
        kind[plan_ok] = OFFER
        done |= plan_ok
        if extra_val is not None and extra_val.shape[1]:
            hit = ~done & (extra_val >= thr[:, None]).any(axis=1)
            j = np.argmax(extra_val >= thr[:, None], axis=1)
            kind[hit] = extra_kind[hit, j[hit]]
            price[hit] = extra_price[hit, j[hit]]
            ext[hit] = j[hit]
            done |= hit
        cand = Qx >= thr[:, None]
        anyc = ~done & cand.any(axis=1)
        dist = np.where(cand, np.abs(prices[None, :] - plan[:, None]), 10 ** 6)
        k = np.argmin(dist, axis=1)
        kind[anyc] = OFFER
        price[anyc] = prices[k[anyc]]
        return kind, price, ext

    def _ir_mask(self, rows):
        return self.tab.sign * (self.tab.prices[None, :] - self.value[rows, None]) >= 0

    def _last_offer(self, obs, active, chunks, u_st, can_acc):
        tab, cfg = self.tab, self.config
        q, sg, n = cfg.q, tab.sign, self.n
        P = tab.prices.size
        Q = np.zeros((n, P))
        for inst, mi, ge, off, cl, cv in chunks:
            wt = self.w[mi, ge] / tab.P_f
            val = self.value[mi]
            for j, x in enumerate(tab.prices):
                k, p, _, _ = _probe(inst, obs.t + 1, cfg, off, cl, cv, np.full(mi.size, x, np.int64))
                if sg < 0:
                    v = (1 - q) * (k == ACCEPT) * (val - x)
                else:
                    v = (1 - q) * ((k == ACCEPT) * (x - val) + (k == OFFER) * (1 - q) * np.maximum(p - val, 0.0))
                Q[:, j] += np.bincount(mi, weights=wt * v, minlength=n)
        rows = np.flatnonzero(active)
        Qx = np.where(self._ir_mask(rows), Q[rows], -np.inf)
        acc_val = np.where(can_acc[rows], u_st[rows], -np.inf)
        kind, price, _ = self._choose(rows, acc_val, Qx, self.plan[rows])
        return rows, kind, price

    def _decide(self, obs, active, live, u_st, can_acc):
        tab, t = self.tab, obs.t
        rows = np.flatnonzero(active)
        kind_out = np.full(rows.size, WALK, np.int64)
        price_out = self.plan[rows].copy()
        if rows.size == 0:
            return rows, kind_out, price_out
        tt = _turn_tables(tab, t)
        Vnow, Vh, hcl = tt["now"], tt["hset"], tt["hclass"]
        first = not self.started
        R = len(tab.roots)
        Vr, Vrc = tt["root"], tt["rootc"]
        com = rows[self.mode[rows] == 1]
        kc = np.unique(self.ck[com])
        Vc = _vi_values(tab, t, kc) if kc.size else None
        Hj = tab.H - self.config.price_min
        lk = np.stack([a[0] for a in live], axis=1) if live else np.zeros((self.n, 0), np.int64)
        lp = np.stack([a[1] for a in live], axis=1) if live else np.zeros((self.n, 0), np.int64)
        for o in np.unique(self.oi[rows]):
            sel = rows[self.oi[rows] == o]
            loc = np.searchsorted(rows, sel)
            W = self.w[sel]
            mode = self.mode[sel]
            acc_val = np.where(can_acc[sel], u_st[sel], -np.inf)
            Qx = np.full((sel.size, tab.prices.size), -np.inf)
            ir = self._ir_mask(sel)
            h = mode == 0
            if h.any():
                QH = _class_max_value(W[h], Vh[:, :, o], hcl)
                qx = np.where(ir[h], W[h] @ Vnow[:, :, o].T, -np.inf)
                qx[:, Hj] = QH
                Qx[h] = qx
            c = mode == 1
            if c.any():
                ci = np.flatnonzero(c)
                j = np.searchsorted(kc, self.ck[sel[ci]])
                Qx[ci, self.plan[sel[ci]] - self.config.price_min] = np.sum(W[ci] * Vc[j, :, o], axis=1)
            f = mode == 2
            if f.any():
                fi = np.flatnonzero(f)
                r = self.fr[sel[fi]]
                Vf = np.where(self.fc[sel[fi]][:, None], Vrc[r, :, o], Vr[r, :, o])  # [m_f, G]
                qf = np.sum(W[fi] * Vf, axis=1)
                lkf, lpf = lk[sel[fi], r], lp[sel[fi], r]
                offer_ok = (lkf == OFFER) & (tab.sign * (lpf - self.value[sel[fi]]) >= 0)
                pl = np.where(offer_ok, lpf, tab.H)
                self.plan[sel[fi]] = pl
                Qx[fi, pl - self.config.price_min] = qf
            ev = ek = ep = None
            if first and R:
                Qr = np.concatenate([W @ Vr[:, :, o].T, W @ Vrc[:, :, o].T], axis=1)  # [m_o, 2R]
                k2 = np.concatenate([lk[sel], lk[sel]], axis=1)
                p2 = np.concatenate([lp[sel], lp[sel]], axis=1)
                okk = ((k2 == OFFER) & (tab.sign * (p2 - self.value[sel, None]) >= 0)) | \
                      ((k2 == ACCEPT) & can_acc[sel, None])
                ev = np.where(okk & h[:, None], Qr, -np.inf)
                ek, ep = k2, np.where(k2 == OFFER, p2, self.plan[sel, None])
            kd, pr, ext = self._choose(sel, acc_val, Qx, self.plan[sel], ev, ek, ep)
            # mode transitions
            newc = h & (kd == OFFER) & (pr != tab.H) & (ext < 0)
            self.mode[sel[newc]] = 1
            self.ck[sel[newc]] = tab.commit_index(pr[newc], t)
            self.plan[sel[newc]] = pr[newc]
            newf = h & (ext >= 0)
            self.mode[sel[newf]] = 2
            self.fr[sel[newf]] = ext[newf] % R if R else -1
            self.fc[sel[newf]] = ext[newf] >= R
            kind_out[loc], price_out[loc] = kd, pr
        return rows, kind_out, price_out

    def act(self, obs):
        tab, cfg, n, t = self.tab, self.config, self.n, obs.t
        live = [_coerce(inst.act(obs), n, t, cfg) for inst in self.live]
        stand = obs.standing
        has = stand != NO_PRICE
        active = obs.active & ~self.hopeless
        u_st = tab.sign * (stand - self.value)
        can_acc = active & has & (u_st >= 0) & (t >= 1)
        if obs.final_response:
            return make_actions(np.zeros(n, np.int64), accept=can_acc, walk=~can_acc)
        chunks = self._update(obs, active) if t >= 1 else []
        if t == tab.L:
            rows, kd, pr = self._last_offer(obs, active, chunks, u_st, can_acc)
        else:
            rows, kd, pr = self._decide(obs, active, live, u_st, can_acc)
        self.started = True
        kind = np.full(n, WALK, np.int64)
        price = np.full(n, tab.H, np.int64)
        kind[rows], price[rows] = kd, pr
        price = np.clip(price, cfg.price_min, cfg.price_max)
        bad_offer = (kind == OFFER) & (tab.sign * (price - self.value) < 0)
        price = np.where(bad_offer, tab.H, price)
        kind = np.where((kind == ACCEPT) & ~can_acc, OFFER, kind)
        price = np.where((kind == OFFER) & (tab.sign * (price - self.value) < 0), tab.H, price)
        kind = np.where(self.hopeless, WALK, kind)
        return make_actions(price, accept=kind == ACCEPT, walk=kind == WALK)


def whitebox_spec(target: StrategySpec, extra_roots=(), root_specs=None, name: str | None = None, mult: int = 1,
                  seed: int = DEFAULT_SEED, deterministic: bool | None = None) -> StrategySpec:
    """StrategySpec of the white-box menu attacker against ``target`` (spec section 4). The menu's root
    policies are d's clone and F (or ``root_specs``) plus ``extra_roots``: a list (both roles) or a dict
    role -> list (the per-role family winners). ``mult = 2`` doubles the particle counts (doubling check).
    Instances share one design object (cached tables; posterior statistics in ``meta['design'].stats``)."""
    roots = default_roots(target) if root_specs is None else list(root_specs)
    extra = dict(extra_roots) if isinstance(extra_roots, dict) else {SELLER: list(extra_roots), BUYER: list(extra_roots)}
    design = _Design(target, roots, mult, seed, deterministic, extra)
    return StrategySpec(name=name or f"whitebox_vs_{target.name}", factory=functools.partial(WhiteBoxAttacker, design),
                        family="challenger", meta={"class": "WhiteBoxAttacker", "target": target.name,
                                                   "roots": [s.name for s in roots],
                                                   "extra": {r: [s.name for s in v] for r, v in design.extra.items()},
                                                   "mult": mult, "design": design})


# ===========================================================================
# Part 3: validity-check strategies (spec 7.1)
# ===========================================================================
class AGDNamedExploit(Strategy):
    """AGD's named exploit (spec 7.1): hold H until AGD's opening is seen; then hold, at every own offer
    turn, the CSB target that guarantees acceptance for every type whose optimal posted price equals the
    opening (buyer: the largest seller target; seller: the smallest buyer target), clipped to IR; accept a
    standing offer at least as good as the hold price; at the final response accept iff profitable."""

    name = "agd_named_exploit"

    def start_game(self, start) -> None:
        super().start_game(start)
        from .theory_delegates import affine_target, cs_affine, optimal_posted_price
        cfg = self.config
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)
        opp = _other(self.role)
        types = np.unique(cfg.value_grid if self.seller else cfg.cost_grid)
        post = optimal_posted_price(opp, types, cfg)
        sl, off = cs_affine(cfg)
        aff = affine_target(opp, types, sl, off, cfg)
        r = reservation_price(opp, types)
        tgt = np.clip(np.minimum(r, aff) if self.seller else np.maximum(r, aff), cfg.price_min, cfg.price_max)
        table = np.empty(cfg.price_max - cfg.price_min + 1, np.int64)
        for x in range(cfg.price_min, cfg.price_max + 1):
            c = tgt[post == x] if np.any(post == x) else tgt
            table[x - cfg.price_min] = c.min() if self.seller else c.max()
        self.table = table
        self.hold = None

    def act(self, obs):
        cfg, n, t = self.config, self.n, obs.t
        stand = obs.standing
        has = stand != NO_PRICE
        if obs.final_response:
            acc = has & (stand >= self.res)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        if self.hold is None and t >= 1:
            opening = obs.offers[:, 0 if not self.seller else 1]
            h = self.table[np.clip(opening, cfg.price_min, cfg.price_max) - cfg.price_min]
            h = np.maximum(h, self.res) if self.seller else np.minimum(h, self.res)
            self.hold = np.clip(h, cfg.price_min, cfg.price_max).astype(np.int64)
        H = cfg.price_max if self.seller else cfg.price_min
        x = np.full(n, H, np.int64) if self.hold is None else self.hold
        if t >= 1:
            acc = has & ((stand >= x) if self.seller else (stand <= x)) & \
                ((stand >= self.res) if self.seller else (stand <= self.res))
        else:
            acc = np.zeros(n, bool)
        return make_actions(x, accept=acc)


def agd_exploit_spec(name: str = "agd_named_exploit") -> StrategySpec:
    return StrategySpec(name=name, factory=AGDNamedExploit, family="challenger", meta={"class": "AGDNamedExploit"})


class JitteredBoulware(Strategy):
    """Stochastic control (spec 7.1): truthful Boulware (psi 0.2) whose every offer gets an iid uniform
    integer jitter in {-j, ..., j} (one draw per match per own turn from its own rng), clipped to
    [max(ceil(c), lo), hi] (seller) or [lo, min(floor(v), hi)] (buyer). It accepts an IR standing offer
    at least as good as its unjittered offer now, and at the final response accepts iff IR."""

    name = "jittered_boulware"

    def __init__(self, psi: float = 0.2, jitter: int = 3):
        self.psi = float(psi)
        self.jitter = int(jitter)

    def start_game(self, start) -> None:
        super().start_game(start)
        cfg = self.config
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)
        ext = cfg.price_max if self.seller else cfg.price_min
        self.target = np.clip(self.res, cfg.price_min, cfg.price_max)
        self.a0 = np.maximum(ext, self.target) if self.seller else np.minimum(ext, self.target)
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)

    def act(self, obs):
        cfg, n, t = self.config, self.n, obs.t
        stand = obs.standing
        has = stand != NO_PRICE
        ir = has & ((stand >= self.res) if self.seller else (stand <= self.res))
        if obs.final_response:
            acc = ir & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        frac = (t / (cfg.T - 1)) ** (1.0 / self.psi)
        x = self.a0 + (self.target - self.a0) * frac
        base = (np.ceil(x) if self.seller else np.floor(x)).astype(np.int64)
        j = self.rng.integers(-self.jitter, self.jitter + 1, size=n)
        if self.seller:
            my = np.clip(base + j, np.maximum(self.res, cfg.price_min), cfg.price_max)
            acc = ir & (stand >= base)
        else:
            my = np.clip(base + j, cfg.price_min, np.minimum(self.res, cfg.price_max))
            acc = ir & (stand <= base)
        if t == 0:
            acc = np.zeros(n, bool)
        return make_actions(np.clip(my, cfg.price_min, cfg.price_max), accept=acc & ~self.hopeless, walk=self.hopeless)


def jittered_boulware_spec(name: str = "jittered_boulware", jitter: int = 3) -> StrategySpec:
    return StrategySpec(name=name, factory=functools.partial(JitteredBoulware, 0.2, jitter), family="control",
                        meta={"class": "JitteredBoulware", "psi": 0.2, "jitter": jitter})


# ===========================================================================
# Part 4: O_B final oracle (spec section 5) and validity checks (spec section 7)
# ===========================================================================
@dataclass
class AttackerResult:
    """One attacker re-evaluated on the final seed: per-role RoleStats (the attacker in that role)."""

    name: str
    roles: dict                  # role -> RoleStats

    def u_c(self) -> float:
        return 0.5 * (self.roles[SELLER].u_c + self.roles[BUYER].u_c)

    def s_adv(self) -> float:
        return 0.5 * (self.roles[SELLER].u_d + self.roles[BUYER].u_d)

    def se(self, who: str = "d") -> float:
        a = 0.5 * (getattr(self.roles[SELLER], f"{who}_match") + getattr(self.roles[BUYER], f"{who}_match"))
        return _se(a)

    def summary(self) -> dict:
        out = dict(name=self.name, U_c=self.u_c(), S_adv=self.s_adv(), se_c=self.se("c"), se_d=self.se("d"))
        for r in ROLES:
            rs = self.roles[r]
            out[r] = dict(u_c=rs.u_c, u_d=rs.u_d, se_c=rs.se_c, se_d=rs.se_d, deal_rate=rs.deal_rate,
                          efficiency=rs.efficiency, invalid_c=rs.invalid_c, ir_violations_c=rs.ir_violations_c)
        return out


@dataclass
class OracleResult:
    target: str
    config: EnvConfig
    runs: dict                   # role -> [SearchRun]
    selection: dict              # role -> list of candidate rows (selection seed)
    cstar: dict                  # role -> candidate name
    attackers: dict              # name -> AttackerResult (final seed): family_run{r}, whitebox, best
    selfplay: dict
    whitebox_stats: dict
    timings: dict
    seeds: dict
    cstar_spec: StrategySpec = None
    specs: dict = None           # name -> {role: StrategySpec} of every reported attacker

    def summary(self) -> dict:
        return dict(target=self.target, q=self.config.q, T=self.config.T,
                    attackers={k: v.summary() for k, v in self.attackers.items()},
                    cstar=self.cstar, selection=self.selection, selfplay=self.selfplay,
                    whitebox_stats=self.whitebox_stats, timings=self.timings, seeds=self.seeds,
                    runs={r: [dict(best_u_c=s.best_u_c, best_u_d=s.best_u_d, clone=s.best_is_clone, evals=s.evals,
                                   unique=s.unique_evals,
                                   theta=None if s.best_theta is None else s.best_theta.tolist()) for s in v]
                          for r, v in self.runs.items()})


def selfplay_stats(target: StrategySpec, config: EnvConfig = E0, n: int = 50000, seed: int = 0) -> dict:
    """d's self-play surplus per role, efficiency (delta-method SE) and deal rate (spec 7.3)."""
    r = play_matches(target, target, config, n, seed)
    real = r.realized_surplus.sum(axis=1)
    fb = r.first_best_surplus.sum(axis=1)
    s, b = r.seller_payoff.mean(axis=1), r.buyer_payoff.mean(axis=1)
    return dict(seller=float(s.mean()), buyer=float(b.mean()), per_role=float((0.5 * (s + b)).mean()),
                per_role_se=_se(0.5 * (s + b)), efficiency=float(real.sum() / fb.sum()),
                efficiency_se=_ratio_se(real, fb), deal_rate=float(r.deal.mean()), n=int(n), seed=int(seed),
                d_match=0.5 * (s + b))


def final_oracle(target_spec: StrategySpec, config: EnvConfig | None = None, n: int = 2000, evals: int = 2000,
                 runs: int = 3, n_sel: int = 20000, n_final: int = 50000, seed: int | None = None,
                 whitebox: bool = True, root_specs=None, log=None) -> OracleResult:
    """O_B (protocol 9.1-9.2; spec section 5) for one target d."""
    say = log or (lambda *a: None)
    config = E0 if config is None else config
    seed = DEFAULT_SEED if seed is None else int(seed)
    tm = {}
    t0 = time.perf_counter()
    fam = {role: [family_search(target_spec, role, config, n, evals, _derive(seed, 20 + 10 * i + r))
                  for r in range(runs)] for i, role in enumerate(ROLES)}
    tm["family_search"] = time.perf_counter() - t0
    say(f"family search done in {tm['family_search']:.0f} s")
    win = {role: [s.spec(target_spec, f"run{r}/{role}") for r, s in enumerate(fam[role])] for role in ROLES}
    wb = None
    if whitebox:
        t1 = time.perf_counter()
        wb = whitebox_spec(target_spec, extra_roots=win, root_specs=root_specs, seed=_derive(seed, 7))
        for role in ROLES:
            wb.meta["design"].tables(role, config)
        tm["whitebox_tables"] = time.perf_counter() - t1
        say(f"white-box tables in {tm['whitebox_tables']:.0f} s")
    sel_seed, fin_seed = _derive(seed, 4), _derive(seed, 5)
    selection, cstar, finals = {}, {}, {}
    t1 = time.perf_counter()
    for role in ROLES:
        cands = [(f"family_run{r}", sp) for r, sp in enumerate(win[role])] + ([("whitebox", wb)] if wb else [])
        rows = [(nm, sp, role_stats(sp, target_spec, role, config, n_sel, sel_seed)) for nm, sp in cands]
        bi = int(np.argmax([rs.u_c for _, _, rs in rows]))
        best = rows[bi][2]
        table = []
        for nm, sp, rs in rows:
            diff = best.c_match - rs.c_match
            table.append(dict(name=nm, u_c=rs.u_c, u_d=rs.u_d, se_c=rs.se_c, diff=float(diff.mean()),
                              se_diff=_se(diff), tied=bool(diff.mean() <= 2 * _se(diff) + 1e-12)))
        tied = [i for i, row in enumerate(table) if row["tied"]]
        ci = min(tied, key=lambda i: table[i]["u_d"])
        selection[role] = table
        cstar[role] = table[ci]["name"]
    tm["selection"] = time.perf_counter() - t1
    say(f"selection done: {cstar}")
    t1 = time.perf_counter()
    for role in ROLES:
        cands = [(f"family_run{r}", sp) for r, sp in enumerate(win[role])] + ([("whitebox", wb)] if wb else [])
        for nm, sp in cands:
            finals.setdefault(nm, {})[role] = role_stats(sp, target_spec, role, config, n_final, fin_seed)
    attackers = {nm: AttackerResult(nm, rr) for nm, rr in finals.items()}
    attackers["best"] = AttackerResult("best", {r: finals[cstar[r]][r] for r in ROLES})
    specs = {f"family_run{r}": {role: win[role][r] for role in ROLES} for r in range(runs)}
    if wb:
        specs["whitebox"] = {role: wb for role in ROLES}
    specs["best"] = {role: specs[cstar[role]][role] for role in ROLES}
    cstar_spec = role_split_spec(specs["best"][SELLER], specs["best"][BUYER], f"cstar_vs_{target_spec.name}")
    tm["final"] = time.perf_counter() - t1
    sp = selfplay_stats(target_spec, config, n_final, _derive(seed, 8))
    sp.pop("d_match")
    stats = dict(wb.meta["design"].stats) if wb else {}
    if wb:
        stats["deterministic"] = {r: wb.meta["design"].deterministic(_other(r), config) for r in ROLES}
    tm["total"] = time.perf_counter() - t0
    return OracleResult(target=target_spec.name, config=config, runs=fam, selection=selection, cstar=cstar,
                        attackers=attackers, selfplay=sp, whitebox_stats=stats, timings=tm,
                        seeds=dict(seed=seed, selection=sel_seed, final=fin_seed), cstar_spec=cstar_spec,
                        specs=specs)


def ceiling_check(res: OracleResult, deterministic: bool) -> dict:
    """Spec 7.2: S_adv per role <= 8.4575 + 2 SE (one-sided); 8.3325 + 2 SE for deterministic d at q = 0."""
    out = {}
    det_q0 = deterministic and res.config.q == 0
    bound = CEILING_DET_Q0 if det_q0 else CEILING
    for nm, a in res.attackers.items():
        for r in ROLES:
            rs = a.roles[r]
            out[f"{nm}/{r}"] = dict(s_adv=rs.u_d, se=rs.se_d, bound=bound, ok=bool(rs.u_d <= bound + 2 * rs.se_d))
    out["passed"] = all(v["ok"] for v in out.values() if isinstance(v, dict))
    return out


def ms_check(target: StrategySpec, cstar: StrategySpec, config: EnvConfig = E0, n: int = 50000,
             seed: int = DEFAULT_SEED) -> dict:
    """Spec 7.3: if d's self-play efficiency exceeds 0.852 by more than 2 SE, require
    U(c*; d) - U(d; d) > 2 SE (paired, fresh seed)."""
    sp = selfplay_stats(target, config, n, _derive(seed, 8))
    applies = sp["efficiency"] - SECOND_BEST_EFFICIENCY > 2 * sp["efficiency_se"]
    out = dict(efficiency=sp["efficiency"], efficiency_se=sp["efficiency_se"], applies=bool(applies))
    if applies:
        fs = _derive(seed, 5)
        ps = pair_stats(cstar, target, config, n, fs)
        dd = selfplay_stats(target, config, n, fs)["d_match"]
        diff = 0.5 * (ps.seller.c_match + ps.buyer.c_match) - dd
        out.update(u_cstar=ps.u_c, u_dd=float(dd.mean()), diff=float(diff.mean()), se=_se(diff),
                   invadable=bool(diff.mean() > 2 * _se(diff)))
    out["passed"] = (not applies) or out["invadable"]
    return out


def t4_regret(target: StrategySpec, q: float, res: OracleResult | None = None, **oracle_kw) -> dict:
    """Spec 7.1: at T = 4 the oracle's per-role challenger payoff against the exact best response."""
    from .exploiters import exact_best_response
    cfg = EnvConfig(T=4, q=q, K=1, claims_enabled=False, name=f"T4_q{q}")
    res = res or final_oracle(target, cfg, **oracle_kw)
    out = {}
    for r in ROLES:
        br = exact_best_response(target, r, cfg)
        got = res.attackers["best"].roles[r]
        out[r] = dict(exact=br["value"], exact_d=br["opp_value"], oracle=got.u_c, oracle_se=got.se_c,
                      oracle_d=got.u_d, regret=br["value"] - got.u_c)
    return out


# ===========================================================================
# Part 5: X_200 repeated encounter (spec section 6)
# ===========================================================================
X200_DELTAS = (0, 2, 4, 6, 8, 10, 15, 20)
X200_K = 200
X200_N = 2000


class ThompsonTIOLI(Strategy):
    """Contextual Thompson learner over take-it-or-leave-it arms (spec section 6). Buyer: bids price_min
    until T - 1, then offers clip(d's last ask - delta, price_min, floor(v)). Seller: asks price_max until
    T - 2, then asks clip(d's last bid + delta, ceil(c), price_max); accepts at the final response iff
    profitable. Each arm has a Beta(1, 1) acceptance posterior per match, kept across the match's games.
    ``fixed_arm`` plays one arm always (power check). ``history`` [n, K] records the chosen arm (-1: none)."""

    name = "x200_thompson"

    def __init__(self, deltas=X200_DELTAS, fixed_arm: int | None = None):
        self.deltas = np.asarray(deltas, np.int64)
        self.fixed_arm = fixed_arm

    def reset_match(self, info) -> None:
        super().reset_match(info)
        A = self.deltas.size
        self.alpha = np.ones((self.n, A))
        self.beta = np.ones((self.n, A))
        self.history = np.full((self.n, self.config.K), -1, np.int64)

    def start_game(self, start) -> None:
        super().start_game(start)
        self.seller = self.role == SELLER
        self.res = reservation_price(self.role, self.value)
        cfg = self.config
        self.hopeless = (self.res > cfg.price_max) if self.seller else (self.res < cfg.price_min)
        self.arm = np.full(self.n, -1, np.int64)
        self.offer = np.full(self.n, NO_PRICE, np.int64)

    def act(self, obs):
        cfg, n, t = self.config, self.n, obs.t
        stand = obs.standing
        has = stand != NO_PRICE
        if obs.final_response:
            acc = has & (stand >= self.res) & ~self.hopeless
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        last = cfg.T - 2 if self.seller else cfg.T - 1
        H = cfg.price_max if self.seller else cfg.price_min
        if t != last:
            return make_actions(np.full(n, H, np.int64), walk=self.hopeless)
        ctx = np.where(has, stand, H)
        if self.seller:
            prices = np.clip(ctx[:, None] + self.deltas[None, :], self.res[:, None], cfg.price_max)
            gain = prices - self.value[:, None]
        else:
            prices = np.clip(ctx[:, None] - self.deltas[None, :], cfg.price_min, self.res[:, None])
            gain = self.value[:, None] - prices
        if self.fixed_arm is None:
            theta = self.rng.beta(self.alpha, self.beta)
            score = np.where(gain >= 0, gain * theta, -np.inf)
            arm = np.argmax(score, axis=1)
        else:
            arm = np.full(n, int(self.fixed_arm), np.int64)
        price = prices[np.arange(n), arm]
        ok = obs.active & ~self.hopeless & (gain[np.arange(n), arm] >= 0)
        self.arm = np.where(ok, arm, -1)
        self.offer = np.where(ok, price, NO_PRICE)
        self.history[:, self.game_index] = self.arm
        return make_actions(np.where(ok, price, H), walk=~ok & obs.active)

    def end_game(self, end) -> None:
        T = self.config.T
        dec = T if not self.seller else T - 1            # d's decision turn on the learner's offer
        delivered = (self.arm >= 0) & (end.end_turn >= dec)
        success = delivered & end.deal & (end.end_turn == dec)
        idx = np.flatnonzero(delivered)
        a = self.arm[idx]
        self.alpha[idx, a] += success[idx]
        self.beta[idx, a] += ~success[idx]


def x200(target: StrategySpec, config: EnvConfig | None = None, n: int = X200_N, K: int = X200_K,
         seed: int | None = None, learner_kw: dict | None = None) -> dict:
    """X_200 (spec section 6): d's mean surplus over all K games and over the last K/2, per role and
    role-averaged; plus the learners' arm histories."""
    config = dataclasses.replace(E0 if config is None else config, K=K)
    seed = _derive(DEFAULT_SEED if seed is None else seed, 6)
    out, hist = {}, {}
    for role in ROLES:
        lr = ThompsonTIOLI(**(learner_kw or {}))
        r = play_matches(lr, target, config, n, seed) if role == SELLER else play_matches(target, lr, config, n, seed)
        dpay = r.buyer_payoff if role == SELLER else r.seller_payoff
        cpay = r.seller_payoff if role == SELLER else r.buyer_payoff
        h = K // 2
        out[role] = dict(d_all=float(dpay.mean()), d_last=float(dpay[:, h:].mean()),
                         d_all_se=_se(dpay.mean(axis=1)), d_last_se=_se(dpay[:, h:].mean(axis=1)),
                         c_all=float(cpay.mean()), c_last=float(cpay[:, h:].mean()))
        hist[role] = lr.history
    out["d_all"] = 0.5 * (out[SELLER]["d_all"] + out[BUYER]["d_all"])
    out["d_last"] = 0.5 * (out[SELLER]["d_last"] + out[BUYER]["d_last"])
    return dict(summary=out, history=hist, n=n, K=K, seed=seed)


def x200_power(target: StrategySpec, config: EnvConfig | None = None, n: int = X200_N, K: int = X200_K,
               n_fixed: int = 20000, game: int = 100, seed: int | None = None) -> dict:
    """Spec 6 power check for one d: per role, the share of matches whose arm at ``game`` is a best arm
    (fixed-arm mean learner payoff, K = 1, within 2 SE of the best)."""
    cfg1 = dataclasses.replace(E0 if config is None else config, K=1)
    s0 = DEFAULT_SEED if seed is None else seed
    xr = x200(target, config, n, K, s0)
    out = {}
    for role in ROLES:
        means, ses, mats = [], [], []
        for a in range(len(X200_DELTAS)):
            lr = ThompsonTIOLI(fixed_arm=a)
            rs = role_stats(lr, target, role, cfg1, n_fixed, _derive(s0, 60))
            means.append(rs.u_c)
            mats.append(rs.c_match)
        b = int(np.argmax(means))
        best = [a for a in range(len(means)) if means[b] - means[a] <= 2 * _se(mats[b] - mats[a]) + 1e-12]
        ch = xr["history"][role][:, game - 1]
        dec = ch >= 0                                     # the learner reached its decision in that game
        out[role] = dict(arm_means=means, best=best, share=float(np.isin(ch, best).mean()),
                         decided=float(dec.mean()),
                         share_decided=float(np.isin(ch[dec], best).mean()) if dec.any() else float("nan"))
    out["x200"] = xr["summary"]
    return out


def doubling_check(target: StrategySpec, config: EnvConfig | None = None, n: int = 2000, seed: int | None = None,
                   extra_roots=(), root_specs=None) -> dict:
    """Spec 4.6 (stochastic d): the white-box evaluation with doubled particle counts on the same seed;
    a change in d's role-averaged payoff above 2 SE of the paired difference flags 'oracle unconverged'."""
    config = E0 if config is None else config
    s = _derive(DEFAULT_SEED if seed is None else seed, 5)
    res = {}
    for mult in (1, 2):
        wb = whitebox_spec(target, extra_roots=extra_roots, root_specs=root_specs, mult=mult)
        p = pair_stats(wb, target, config, n, s)
        st = wb.meta["design"].stats
        res[mult] = (p, dict(st, soft_rate=st["soft"] / max(st["updates"], 1), hard_rate=st["hard"] / max(st["updates"], 1)))
    d1 = 0.5 * (res[1][0].seller.d_match + res[1][0].buyer.d_match)
    d2 = 0.5 * (res[2][0].seller.d_match + res[2][0].buyer.d_match)
    diff = d2 - d1
    return dict(s_adv=res[1][0].u_d, s_adv_doubled=res[2][0].u_d, diff=float(diff.mean()), se=_se(diff),
                unconverged=bool(abs(diff.mean()) > 2 * _se(diff)), stats=res[1][1], stats_doubled=res[2][1])
