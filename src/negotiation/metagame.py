"""Meta-game (empirical game) analysis for symmetric strategy populations.

Pure numpy/scipy: no dependency on the negotiation engine.

Conventions
-----------
``M`` is the square payoff matrix of a *symmetric* two-player game:
``M[i, j]`` is the payoff of strategy ``i`` against strategy ``j`` (in this
project: averaged over the seller and buyer roles, in the game's own units).
A population state, or a mixed strategy, ``sigma`` is a probability vector over
the strategies.

Contents
--------
* :func:`regret`, :func:`exploitability` of a population mixture.
* :func:`replicator_dynamics` (discrete time, three discretizations) with
  convergence and cycling diagnostics; :func:`replicator_basins` (basins of
  attraction from many random starts, with end states clustered).
* :func:`alpharank` (single-population alpha-Rank, Omidshafiei et al. 2019)
  and :func:`alpharank_sweep` (the ranking-intensity sweep).
* :func:`nash_average` (Balduzzi et al. 2018) on ``A = M - M.T`` with the
  maximum-entropy Nash equilibrium (:func:`maxent_nash_zero_sum`) and the
  range of every rating over *all* Nash equilibria.
* :func:`symmetric_nash_support_enumeration` (exact, small games) and
  :func:`symmetric_nash_approx` (replicator from many starts plus support
  polishing; reports each result's epsilon).
* :func:`ess_check` (pure or mixed strategy) with invasion barriers against
  pure mutants and, for small games, against all mixed mutants.
* :func:`bootstrap`: resample units (opponents, matches, ...) and recompute
  any statistic.

Tolerances are relative to the payoff scale ``max(1, max|M|)`` unless stated.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

import numpy as np
from scipy.optimize import linprog
from scipy.special import logsumexp
from scipy.stats import norm

__all__ = [
    "regret", "exploitability", "find_clones",
    "ReplicatorResult", "replicator_dynamics", "Basin", "BasinResult", "replicator_basins",
    "AlphaRankResult", "AlphaRankSweep", "alpharank", "alpharank_sweep", "stationary_distribution",
    "ZeroSumSolution", "maxent_nash_zero_sum", "NashAverageResult", "nash_average",
    "SymmetricEquilibrium", "symmetric_nash_support_enumeration", "symmetric_nash_approx",
    "MutantTest", "ESSReport", "ess_check",
    "BootstrapResult", "bootstrap",
]

_HIGHS_OPTS = {"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10}


# ---------------------------------------------------------------------------
# Input helpers
# ---------------------------------------------------------------------------
def _matrix(M) -> np.ndarray:
    M = np.asarray(M, dtype=np.float64)
    if M.ndim != 2 or M.shape[0] != M.shape[1] or M.shape[0] == 0:
        raise ValueError("M must be a non-empty square matrix")
    if not np.all(np.isfinite(M)):
        raise ValueError("M must contain only finite values")
    return M


def _mixture(sigma, n: int) -> np.ndarray:
    x = np.asarray(sigma, dtype=np.float64).reshape(-1)
    if x.shape[0] != n:
        raise ValueError(f"mixture has length {x.shape[0]}, expected {n}")
    if not np.all(np.isfinite(x)) or np.any(x < -1e-9):
        raise ValueError("mixture has negative or non-finite entries")
    s = float(x.sum())
    if abs(s - 1.0) > 1e-6:
        raise ValueError(f"mixture sums to {s}, not 1")
    x = np.clip(x, 0.0, None)
    return x / x.sum()


def _scale(M: np.ndarray) -> float:
    return max(1.0, float(np.max(np.abs(M))))


def _range(M: np.ndarray) -> float:
    r = float(M.max() - M.min())
    return r if r > 0 else 1.0


def _linprog(c, **kw):
    res = linprog(c, method="highs", options=_HIGHS_OPTS, **kw)
    return res


# ---------------------------------------------------------------------------
# Regret and exploitability
# ---------------------------------------------------------------------------
def regret(M, sigma) -> np.ndarray:
    """Per-strategy regret ``r_i = (M sigma)_i - sigma' M sigma``.

    ``r_i`` is what a member of population ``sigma`` gains by switching to pure
    strategy ``i``. ``max_i r_i >= 0``, with equality iff ``sigma`` is a
    symmetric Nash equilibrium.
    """
    M = _matrix(M)
    x = _mixture(sigma, M.shape[0])
    f = M @ x
    return f - float(x @ f)


def exploitability(M, sigma, challenger_rows=None) -> float:
    """``max_i (M sigma)_i - sigma' M sigma`` (the best-response gap).

    ``challenger_rows`` (optional, shape ``[k, n]``) holds the payoffs
    ``u(c, j)`` of outside challengers (e.g. best responses found by a search
    oracle) against each strategy ``j``; they enter the max. The result is
    then only a lower bound on the true exploitability, limited by the oracle.
    """
    M = _matrix(M)
    x = _mixture(sigma, M.shape[0])
    f = M @ x
    best = float(f.max())
    if challenger_rows is not None:
        C = np.atleast_2d(np.asarray(challenger_rows, dtype=np.float64))
        if C.shape[1] != M.shape[0]:
            raise ValueError("challenger_rows must have one column per strategy")
        best = max(best, float((C @ x).max()))
    return max(best - float(x @ f), 0.0)


def find_clones(M, tol: float = 1e-12) -> list:
    """Groups of payoff-identical strategies (same row and same column of M)."""
    M = _matrix(M)
    n = M.shape[0]
    atol = tol * _scale(M)
    label = -np.ones(n, dtype=int)
    groups = []
    for i in range(n):
        if label[i] >= 0:
            continue
        label[i] = len(groups)
        g = [i]
        for j in range(i + 1, n):
            if (label[j] < 0 and np.allclose(M[i], M[j], rtol=0, atol=atol)
                    and np.allclose(M[:, i], M[:, j], rtol=0, atol=atol)):
                label[j] = label[i]
                g.append(j)
        groups.append(g)
    return groups


# ---------------------------------------------------------------------------
# Replicator dynamics
# ---------------------------------------------------------------------------
_REPLICATOR_METHODS = ("exp", "euler", "maynard_smith")


@dataclass
class ReplicatorResult:
    """Outcome and diagnostics of one replicator run.

    ``velocity`` is ``|x_{t+1} - x_t|_1 / step`` at the last step (the L1 norm
    of the replicator vector field, in payoff units); the run has *converged*
    when it falls below ``tol * payoff_range``. A converged end state is a rest
    point; ``is_nash`` says whether it is also a symmetric Nash equilibrium
    (rest points on the boundary need not be). For a non-converged run,
    ``amplitude`` (largest peak-to-peak range of any share over the second half
    of the run) and ``cycling`` flag persistent oscillation, and
    ``time_average`` (mean state over the second half) is reported with its
    exploitability; in zero-sum games such as rock-paper-scissors the time
    average approaches the Nash equilibrium although the state never does.
    """

    x: np.ndarray
    converged: bool
    n_iter: int
    velocity: float
    exploitability: float
    is_nash: bool
    time_average: np.ndarray
    time_average_exploitability: float
    amplitude: float
    cycling: bool
    clipped: bool
    method: str
    step: float
    trajectory: Optional[np.ndarray] = None


def _replicator_batch(M, X0, method, step, max_iter, tol, record_every=0):
    """Run the discrete-time replicator from each row of X0 in lockstep."""
    if method not in _REPLICATOR_METHODS:
        raise ValueError(f"method must be one of {_REPLICATOR_METHODS}")
    if step <= 0:
        raise ValueError("step must be positive")
    X = np.array(X0, dtype=np.float64, copy=True)
    S, n = X.shape
    thresh = tol * _range(M)
    burn = max_iter // 2
    active = np.ones(S, dtype=bool)
    converged = np.zeros(S, dtype=bool)
    n_iter = np.full(S, max_iter, dtype=int)
    velocity = np.full(S, np.inf)
    clipped = np.zeros(S, dtype=bool)
    sum_x = np.zeros((S, n))
    lo = np.full((S, n), np.inf)
    hi = np.full((S, n), -np.inf)
    m_min = float(M.min())
    traj = [X[0].copy()] if record_every else None
    for it in range(max_iter):
        idx = np.flatnonzero(active)
        if idx.size == 0:
            break
        Xa = X[idx]
        F = Xa @ M.T                                   # F[s, i] = (M x_s)_i
        fbar = np.einsum("ij,ij->i", Xa, F)
        if method == "exp":
            Xn = Xa * np.exp(step * (F - F.max(axis=1, keepdims=True)))
        elif method == "euler":
            Xn = Xa + step * Xa * (F - fbar[:, None])
            neg = (Xn < 0).any(axis=1)
            if neg.any():
                clipped[idx[neg]] = True
                Xn = np.clip(Xn, 0.0, None)
        else:  # maynard_smith: x_i (f_i + b) / (fbar + b), background fitness b
            b = 1.0 / step - m_min
            Xn = Xa * (F + b) / (fbar + b)[:, None]
        Xn /= Xn.sum(axis=1, keepdims=True)
        vel = np.abs(Xn - Xa).sum(axis=1) / step
        X[idx] = Xn
        velocity[idx] = vel
        if it >= burn:
            sum_x[idx] += Xn
            lo[idx] = np.minimum(lo[idx], Xn)
            hi[idx] = np.maximum(hi[idx], Xn)
        if record_every and (it + 1) % record_every == 0:
            traj.append(X[0].copy())
        done = vel < thresh
        if done.any():
            d = idx[done]
            converged[d] = True
            n_iter[d] = it + 1
            active[d] = False
    n_avg = max(max_iter - burn, 1)
    tavg = np.where(converged[:, None], X, sum_x / n_avg)
    amp = np.where(converged, 0.0, np.max(np.where(np.isfinite(hi - lo), hi - lo, 0.0), axis=1))
    return dict(X=X, converged=converged, n_iter=n_iter, velocity=velocity, clipped=clipped,
                time_average=tavg, amplitude=amp,
                trajectory=None if traj is None else np.array(traj))


def replicator_dynamics(M, x0=None, *, method: str = "exp", step: Optional[float] = None,
                        max_iter: int = 100_000, tol: float = 1e-9, nash_tol: float = 1e-6,
                        cycle_tol: float = 1e-3, record_every: int = 0) -> ReplicatorResult:
    """Discrete-time replicator dynamics on the symmetric game ``M``.

    Discretizations (``f = M x`` is the fitness vector, ``fbar = x' f``):

    * ``"exp"`` (default): ``x_i <- x_i exp(step * f_i) / Z`` (exponential
      weights; stays in the simplex for any step);
    * ``"euler"``: ``x_i <- x_i + step * x_i (f_i - fbar)`` (clipped at 0 and
      flagged if a step leaves the simplex);
    * ``"maynard_smith"``: ``x_i <- x_i (f_i + b) / (fbar + b)`` with background
      fitness ``b = 1/step - min(M)``.

    All three approximate the continuous replicator ``x_i' = x_i (f_i - fbar)``
    as ``step -> 0``; the default step is ``0.1 / (max(M) - min(M))``. ``x0``
    defaults to the uniform population.
    """
    M = _matrix(M)
    n = M.shape[0]
    x0 = np.full(n, 1.0 / n) if x0 is None else _mixture(x0, n)
    step = 0.1 / _range(M) if step is None else float(step)
    out = _replicator_batch(M, x0[None, :], method, step, int(max_iter), tol, record_every)
    x = out["X"][0]
    eps = exploitability(M, x)
    tavg = out["time_average"][0]
    conv = bool(out["converged"][0])
    amp = float(out["amplitude"][0])
    return ReplicatorResult(
        x=x, converged=conv, n_iter=int(out["n_iter"][0]), velocity=float(out["velocity"][0]),
        exploitability=eps, is_nash=eps <= nash_tol * _scale(M),
        time_average=tavg, time_average_exploitability=exploitability(M, tavg),
        amplitude=amp, cycling=(not conv) and amp > cycle_tol, clipped=bool(out["clipped"][0]),
        method=method, step=step, trajectory=out["trajectory"])


@dataclass
class Basin:
    """One cluster of converged end states."""

    state: np.ndarray          # mean end state of the members (original coordinates)
    class_state: np.ndarray    # the same, with payoff-identical clones merged
    share: float               # fraction of ALL starts that ended here
    se: float                  # binomial standard error of the share
    count: int
    exploitability: float      # of ``state``
    is_nash: bool
    support: tuple


@dataclass
class BasinResult:
    basins: list               # Basin objects, largest share first
    n_starts: int
    n_converged: int
    nonconverged_share: float  # starts that did not converge (e.g. cycling)
    labels: np.ndarray         # basin index per start (-1: not converged)
    starts: np.ndarray
    end_states: np.ndarray
    time_averages: np.ndarray
    clone_groups: list


def replicator_basins(M, n_starts: int = 200, seed: int = 0, *, method: str = "exp",
                      step: Optional[float] = None, max_iter: int = 50_000, tol: float = 1e-9,
                      cluster_tol: float = 1e-3, merge_clones: bool = True,
                      nash_tol: float = 1e-6, starts=None) -> BasinResult:
    """Basins of attraction of the replicator dynamics.

    Runs the replicator from ``n_starts`` starts drawn uniformly on the simplex
    (Dirichlet(1, ..., 1), reproducible from ``seed``; or the given ``starts``),
    clusters the converged end states greedily (L1 distance ``<= cluster_tol``)
    and reports each basin's share of all starts with a binomial SE.

    With ``merge_clones`` (default), payoff-identical strategies are merged
    before clustering: the dynamics cannot separate clones, so their split is
    an arbitrary function of the start and would otherwise show up as a
    continuum of spurious "basins".
    """
    M = _matrix(M)
    n = M.shape[0]
    if starts is None:
        rng = np.random.default_rng(seed)
        starts = rng.dirichlet(np.ones(n), size=int(n_starts))
    else:
        starts = np.atleast_2d(np.asarray(starts, dtype=np.float64))
        starts = np.array([_mixture(s, n) for s in starts])
    S = starts.shape[0]
    step = 0.1 / _range(M) if step is None else float(step)
    out = _replicator_batch(M, starts, method, step, int(max_iter), tol)
    X, conv = out["X"], out["converged"]
    groups = find_clones(M) if merge_clones else [[i] for i in range(n)]
    agg = np.zeros((n, len(groups)))
    for g, members in enumerate(groups):
        agg[members, g] = 1.0
    Y = X @ agg
    labels = -np.ones(S, dtype=int)
    reps = []
    for s in np.flatnonzero(conv):
        for k, r in enumerate(reps):
            if np.abs(Y[s] - r).sum() <= cluster_tol:
                labels[s] = k
                break
        else:
            labels[s] = len(reps)
            reps.append(Y[s].copy())
    found = []
    for k in range(len(reps)):
        mem = labels == k
        cnt = int(mem.sum())
        state = X[mem].mean(axis=0)
        eps = exploitability(M, state)
        share = cnt / S
        found.append(Basin(state=state, class_state=Y[mem].mean(axis=0), share=share,
                           se=math.sqrt(share * (1 - share) / S), count=cnt, exploitability=eps,
                           is_nash=eps <= nash_tol * _scale(M),
                           support=tuple(int(i) for i in np.flatnonzero(state > 1e-6))))
    order = sorted(range(len(found)), key=lambda k: -found[k].count)   # stable: ties by first seen
    new_index = {old: new for new, old in enumerate(order)}
    basins = [found[k] for k in order]
    new_labels = np.array([new_index[int(l)] if l >= 0 else -1 for l in labels], dtype=int)
    return BasinResult(basins=basins, n_starts=S, n_converged=int(conv.sum()),
                       nonconverged_share=float((~conv).mean()), labels=new_labels,
                       starts=starts, end_states=X, time_averages=out["time_average"],
                       clone_groups=groups)


# ---------------------------------------------------------------------------
# alpha-Rank (single population)
# ---------------------------------------------------------------------------
def stationary_distribution(log_P: np.ndarray) -> np.ndarray:
    """Stationary distribution of an irreducible Markov chain from log transition probabilities.

    Uses the Grassmann-Taksar-Heyman state-reduction algorithm carried out in
    log space: it only adds, multiplies and divides non-negative numbers, so it
    stays accurate when transition probabilities differ by hundreds of orders
    of magnitude (very large alpha). The diagonal of ``log_P`` is ignored.
    """
    L = np.array(log_P, dtype=np.float64, copy=True)
    n = L.shape[0]
    if n == 1:
        return np.ones(1)
    np.fill_diagonal(L, -np.inf)
    for k in range(n - 1, 0, -1):
        log_s = logsumexp(L[k, :k])
        if not np.isfinite(log_s):
            raise ValueError("Markov chain is reducible; stationary distribution not unique")
        L[:k, k] -= log_s
        L[:k, :k] = np.logaddexp(L[:k, :k], L[:k, k][:, None] + L[k, :k][None, :])
    log_pi = np.empty(n)
    log_pi[0] = 0.0
    for k in range(1, n):
        log_pi[k] = logsumexp(log_pi[:k] + L[:k, k])
    log_pi -= logsumexp(log_pi)
    return np.exp(log_pi)


def _alpharank_log_fixation(M: np.ndarray, alpha: float, m: int) -> np.ndarray:
    """log rho[s, r]: fixation probability of one mutant r in a resident population of s.

    Single-population model (Omidshafiei et al. 2019): with k mutants among m
    individuals, f_r(k) = ((k-1) M[r,r] + (m-k) M[r,s]) / (m-1) and
    f_s(k) = (k M[s,r] + (m-k-1) M[s,s]) / (m-1);
    rho = 1 / (1 + sum_{l=1}^{m-1} prod_{k=1}^{l} exp(-alpha (f_r(k) - f_s(k)))).
    """
    n = M.shape[0]
    k = np.arange(1, m, dtype=np.float64)                       # 1 .. m-1
    d = np.diag(M)
    Mrr = d[None, :, None]                                       # indexed [s, r, k]
    Mss = d[:, None, None]
    Mrs = M.T[:, :, None]                                        # M[r, s] at [s, r]
    Msr = M[:, :, None]                                          # M[s, r] at [s, r]
    delta = ((k - 1) * Mrr + (m - k) * Mrs - k * Msr - (m - k - 1) * Mss) / (m - 1)
    cum = -alpha * np.cumsum(delta, axis=2)                      # log prod_{k<=l}
    log_terms = np.concatenate([np.zeros((n, n, 1)), cum], axis=2)
    return -logsumexp(log_terms, axis=2)


@dataclass
class AlphaRankResult:
    pi: np.ndarray             # stationary distribution over strategies (the alpha-Rank scores)
    ranking: np.ndarray        # strategy indices, best first (ties keep index order)
    alpha: float
    m: int
    fixation: np.ndarray       # rho[s, r]: fixation probability of mutant r in resident s
    transition: np.ndarray     # Markov chain over monomorphic states


def _ranking(pi: np.ndarray) -> np.ndarray:
    key = np.round(pi, 12)
    return np.argsort(-key, kind="stable")


def alpharank(M, alpha: float = 10.0, m: int = 50) -> AlphaRankResult:
    """Single-population alpha-Rank of the symmetric game ``M``.

    The Markov chain moves between monomorphic populations: from resident
    ``s`` a mutant ``r`` (chosen uniformly among the other strategies) fixates
    with the Fermi-process probability ``rho[s, r]`` (see
    :func:`_alpharank_log_fixation`). The scores are the chain's stationary
    distribution, computed in log space, so very large ``alpha`` is safe.
    ``alpha`` multiplies payoff differences, so its useful range depends on
    the payoff scale; use :func:`alpharank_sweep`.
    """
    M = _matrix(M)
    if m < 2:
        raise ValueError("population size m must be >= 2")
    if alpha < 0:
        raise ValueError("alpha must be >= 0")
    n = M.shape[0]
    if n == 1:
        return AlphaRankResult(np.ones(1), np.zeros(1, dtype=int), float(alpha), m,
                               np.zeros((1, 1)), np.ones((1, 1)))
    log_rho = _alpharank_log_fixation(M, float(alpha), int(m))
    log_C = log_rho - math.log(n - 1)
    pi = stationary_distribution(log_C)
    rho = np.exp(log_rho)
    np.fill_diagonal(rho, 0.0)
    C = np.exp(log_C)
    np.fill_diagonal(C, 0.0)
    np.fill_diagonal(C, 1.0 - C.sum(axis=1))
    return AlphaRankResult(pi=pi, ranking=_ranking(pi), alpha=float(alpha), m=int(m),
                           fixation=rho, transition=C)


@dataclass
class AlphaRankSweep:
    alphas: np.ndarray
    pis: np.ndarray            # [len(alphas), n]
    rankings: np.ndarray       # [len(alphas), n]
    stable_from: Optional[float]  # smallest alpha from which the ranking no longer changes
    m: int


def alpharank_sweep(M, alphas=None, m: int = 50) -> AlphaRankSweep:
    """alpha-Rank over a grid of ranking intensities.

    The default grid is ``logspace(-3, 3, 25) / (max(M) - min(M))``, i.e.
    scale-free in the payoff units. ``stable_from`` is the smallest grid value
    from which the ranking (ties at 12 decimals) is the same at every larger
    grid value; report the ranking there (Omidshafiei et al. recommend a large
    alpha at which the ranking has stabilized).
    """
    M = _matrix(M)
    if alphas is None:
        alphas = np.logspace(-3, 3, 25) / _range(M)
    alphas = np.sort(np.asarray(alphas, dtype=np.float64))
    res = [alpharank(M, a, m) for a in alphas]
    pis = np.array([r.pi for r in res])
    ranks = np.array([r.ranking for r in res])
    stable = None
    for i in range(len(alphas) - 1, -1, -1):
        if np.array_equal(ranks[i], ranks[-1]):
            stable = float(alphas[i])
        else:
            break
    return AlphaRankSweep(alphas=alphas, pis=pis, rankings=ranks, stable_from=stable, m=int(m))


# ---------------------------------------------------------------------------
# Zero-sum games: maximum-entropy Nash equilibrium; Nash averaging
# ---------------------------------------------------------------------------
@dataclass
class ZeroSumSolution:
    """Maximum-entropy optimal strategies of the zero-sum game ``A`` (row maximizes ``p'Aq``)."""

    row: np.ndarray
    col: np.ndarray
    value: float
    row_support: np.ndarray    # union of the supports of ALL optimal row strategies
    col_support: np.ndarray
    row_unique: bool
    col_unique: bool


def _zero_sum_value(A: np.ndarray) -> float:
    n, k = A.shape
    c = np.zeros(n + 1)
    c[-1] = -1.0
    A_ub = np.hstack([-A.T, np.ones((k, 1))])
    A_eq = np.zeros((1, n + 1))
    A_eq[0, :n] = 1.0
    res = _linprog(c, A_ub=A_ub, b_ub=np.zeros(k), A_eq=A_eq, b_eq=[1.0],
                   bounds=[(0, None)] * n + [(None, None)])
    if res.status != 0:
        raise RuntimeError(f"value LP failed: {res.message}")
    return float(res.x[-1])


def _optimal_support(A: np.ndarray, v: float, slack: float, supp_tol: float):
    """Union S of the supports of all row strategies p with A'p >= v - slack, plus LP witnesses."""
    n, k = A.shape
    A_ub, b_ub = -A.T, -(v - slack) * np.ones(k)
    A_eq, b_eq = np.ones((1, n)), [1.0]
    S = np.zeros(n, dtype=bool)
    sols = []
    while True:
        U = ~S
        if not U.any():
            break
        res = _linprog(-U.astype(float), A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                       bounds=[(0, None)] * n)
        if res.status != 0:
            raise RuntimeError(f"support LP failed: {res.message}")
        p = np.clip(res.x, 0.0, None)
        p /= p.sum()
        new = U & (p > supp_tol)
        if sols and not new.any():
            break
        sols.append(p)
        S |= p > supp_tol
        if not new.any():
            break
    return S, sols


def _maxent_on_optimal_set(A, v, S, T, sols, slack):
    """Maximum-entropy point of {p in simplex(S): A[S,j]'p = v (j in T), >= v (j not in T)}.

    ``T`` is the union of the column supports: these constraints are tight on
    the whole optimal set (complementary slackness); the others hold strictly
    somewhere on it (Goldman-Tucker), which gives a strictly feasible start for
    a log-barrier Newton method in the null space of the equality constraints.
    Returns (p on S, unique?).
    """
    Sidx = np.flatnonzero(S)
    nS = Sidx.size
    Tidx = np.flatnonzero(T)
    Uidx = np.flatnonzero(~T)
    As = A[Sidx]                                      # [nS, k]
    start = np.mean([p[Sidx] for p in sols], axis=0)
    G = As[:, Uidx].T                                 # inequality rows: G p >= v
    if Uidx.size:
        # LP: maximize the smallest inequality slack t over the optimal set.
        k = A.shape[1]
        c = np.zeros(nS + 1)
        c[-1] = -1.0
        A_ub = np.vstack([np.hstack([-As.T, np.zeros((k, 1))]),
                          np.hstack([-G, np.ones((Uidx.size, 1))])])
        b_ub = np.concatenate([-(v - slack) * np.ones(k), -v * np.ones(Uidx.size)])
        A_eq = np.zeros((1, nS + 1))
        A_eq[0, :nS] = 1.0
        res = _linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[1.0],
                       bounds=[(0, None)] * nS + [(None, 1.0)])
        if res.status == 0 and res.x[-1] > 0:
            ps = np.clip(res.x[:nS], 0.0, None)
            start = 0.5 * (start + ps / ps.sum())
    # Equality constraints B p = b; project the start onto them.
    B = np.vstack([np.ones((1, nS)), As[:, Tidx].T])
    b = np.concatenate([[1.0], v * np.ones(Tidx.size)])
    p0 = start + np.linalg.lstsq(B, b - B @ start, rcond=None)[0]
    _, sv, Vt = np.linalg.svd(B, full_matrices=True)
    rank = int(np.sum(sv > 1e-10 * max(sv.max(), 1.0)))
    N = Vt[rank:].T                                   # null-space basis, [nS, d]
    if N.shape[1] == 0:                               # the optimal set is a single point
        p = np.clip(p0, 0.0, None)
        return p / p.sum(), True
    if np.any(p0 <= 0):
        raise RuntimeError("no strictly positive start for the max-entropy problem")
    GN = G @ N if Uidx.size else None
    # Barrier slacks s(z) = G (p0 + N z) - v + slack (constraints relaxed by `slack`).
    s0 = (G @ p0 - v + slack) if Uidx.size else None
    if Uidx.size and np.any(s0 <= 0):
        raise RuntimeError("no strictly feasible start for the max-entropy problem")
    z = np.zeros(N.shape[1])

    def phi(zz, mu):
        p = p0 + N @ zz
        val = -float(np.sum(p * np.log(p)))
        if mu > 0:
            val += mu * float(np.sum(np.log(s0 + GN @ zz)))
        return val

    mus = [0.0] if not Uidx.size else [10.0 ** (-e) for e in range(1, 15)]
    for mu in mus:
        for _ in range(200):
            p = p0 + N @ z
            g = N.T @ (-np.log(p) - 1.0)
            H = -(N.T * (1.0 / p)) @ N
            if mu > 0:
                s = s0 + GN @ z
                g = g + mu * GN.T @ (1.0 / s)
                H = H - mu * (GN.T * (1.0 / s ** 2)) @ GN
            dz = np.linalg.solve(-H, g)
            dec = float(g @ dz)
            if dec < 1e-22:
                break
            t = 1.0
            Nd = N @ dz
            while np.any(p + t * Nd <= 0) or (mu > 0 and np.any(s0 + GN @ (z + t * dz) <= 0)):
                t *= 0.5
            f0 = phi(z, mu)
            while phi(z + t * dz, mu) < f0 + 0.25 * t * dec and t > 1e-14:
                t *= 0.5
            z = z + t * dz
            if t * np.abs(dz).max() < 1e-16:
                break
    p = p0 + N @ z
    p = np.clip(p, 0.0, None)
    return p / p.sum(), False


def maxent_nash_zero_sum(A, support_tol: float = 1e-7) -> ZeroSumSolution:
    """Maximum-entropy Nash equilibrium of the two-player zero-sum game ``A``.

    The row player maximizes ``p' A q``. Steps: (1) the game value by LP (0
    exactly for antisymmetric ``A``); (2) the union of the supports of all
    optimal strategies, by repeated LPs; (3) the entropy maximizer over the
    optimal polytope, by Newton's method in the null space of the constraints
    that are tight on the whole polytope, with a log barrier for the others.
    The maximizer is unique (entropy is strictly concave). Strategies whose
    largest optimal share is below ``support_tol`` are treated as outside the
    support (LP solutions carry noise of order 1e-10 / payoff gap).
    """
    A = np.asarray(A, dtype=np.float64)
    if A.ndim != 2 or 0 in A.shape or not np.all(np.isfinite(A)):
        raise ValueError("A must be a finite non-empty matrix")
    sc = max(1.0, float(np.abs(A).max()))
    anti = A.shape[0] == A.shape[1] and np.allclose(A, -A.T, rtol=0, atol=1e-12 * sc)
    v = 0.0 if anti else _zero_sum_value(A)
    slack = 0.0 if anti else 1e-10 * sc          # the value is exact for antisymmetric A
    S_row, sols_row = _optimal_support(A, v, slack, support_tol)
    if anti:
        S_col, sols_col = S_row, sols_row
    else:
        S_col, sols_col = _optimal_support(-A.T, -v, slack, support_tol)
    p_S, row_unique = _maxent_on_optimal_set(A, v, S_row, S_col, sols_row, slack)
    row = np.zeros(A.shape[0])
    row[S_row] = p_S
    if anti:
        col, col_unique = row.copy(), row_unique
    else:
        q_S, col_unique = _maxent_on_optimal_set(-A.T, -v, S_col, S_row, sols_col, slack)
        col = np.zeros(A.shape[1])
        col[S_col] = q_S
    return ZeroSumSolution(row=row, col=col, value=v, row_support=np.flatnonzero(S_row),
                           col_support=np.flatnonzero(S_col), row_unique=row_unique,
                           col_unique=col_unique)


@dataclass
class NashAverageResult:
    """Nash averaging (Balduzzi et al. 2018) of a symmetric meta-game.

    ``ratings[i] = (A p)_i`` with ``A = M - M.T`` and ``p`` the max-entropy
    Nash equilibrium of the zero-sum game ``A``: strategy ``i``'s average
    payoff margin (own payoff minus opponent's) against the Nash mixture.
    Ratings are <= 0, and 0 on the support. CAVEAT (verified in the tests):
    clone invariance of the ratings holds when the ratings are the same at
    every Nash equilibrium (``ratings_unique``; always true when the
    equilibrium is ``unique``). Otherwise adding copies of a support strategy
    shifts the max-entropy mixture and can change the ratings of strategies
    outside the support; ``rating_bounds`` (min and max of ``(A q)_i`` over all
    Nash ``q``) are clone-invariant and should be reported instead.
    """

    ratings: np.ndarray
    p: np.ndarray
    support: np.ndarray        # strategies in the support of SOME Nash equilibrium
    unique: bool
    ratings_unique: bool
    rating_bounds: Optional[np.ndarray]   # [n, 2]
    value: float
    A: np.ndarray


def nash_average(M, *, antisymmetric_input: bool = False, bounds: bool = True,
                 support_tol: float = 1e-7) -> NashAverageResult:
    """Nash averaging on the antisymmetric transform ``A = M - M.T``.

    Pass ``antisymmetric_input=True`` to give ``A`` directly. Note that the
    transform scores payoff *margins*, which rewards spite in a general-sum
    game; use it as a secondary view next to the general-sum analyses.
    """
    M = _matrix(M)
    A = M if antisymmetric_input else M - M.T
    sc = _scale(A)
    if not np.allclose(A, -A.T, rtol=0, atol=1e-12 * sc):
        raise ValueError("A is not antisymmetric")
    A = 0.5 * (A - A.T)
    sol = maxent_nash_zero_sum(A, support_tol=support_tol)
    p = sol.row
    ratings = A @ p
    n = A.shape[0]
    rb = None
    ratings_unique = bool(sol.row_unique)
    if bounds:
        rb = np.zeros((n, 2))
        S = np.zeros(n, dtype=bool)
        S[sol.row_support] = True
        for i in np.flatnonzero(~S):
            lohi = []
            for sign in (1.0, -1.0):
                res = _linprog(sign * A[i], A_ub=A, b_ub=np.zeros(n),
                               A_eq=np.ones((1, n)), b_eq=[1.0], bounds=[(0, None)] * n)
                if res.status != 0:
                    raise RuntimeError(f"rating-bound LP failed: {res.message}")
                lohi.append(sign * res.fun)
            rb[i] = lohi
        rb[S] = 0.0
        ratings_unique = bool(np.all(rb[:, 1] - rb[:, 0] <= 1e-7 * sc))
    ratings = np.where(np.isin(np.arange(n), sol.row_support), 0.0, ratings)
    return NashAverageResult(ratings=ratings, p=p, support=sol.row_support, unique=sol.row_unique,
                             ratings_unique=ratings_unique, rating_bounds=rb, value=0.0, A=A)


# ---------------------------------------------------------------------------
# Symmetric Nash equilibria of the general-sum symmetric game
# ---------------------------------------------------------------------------
@dataclass
class SymmetricEquilibrium:
    x: np.ndarray
    payoff: float              # x' M x
    support: tuple
    epsilon: float             # exploitability of x (0 up to rounding for an exact equilibrium)
    degenerate: bool = False   # singular support system: x is one point of a continuum
    source: str = ""
    count: int = 1             # approximate method: number of starts that led here


def _support_equilibrium(M: np.ndarray, S: Sequence[int], ptol: float, xtol: float):
    """Symmetric NE with support exactly S, or None. Returns (x, degenerate)."""
    n = M.shape[0]
    S = list(S)
    k = len(S)
    out = np.setdiff1d(np.arange(n), S)
    K = np.zeros((k + 1, k + 1))
    K[:k, :k] = M[np.ix_(S, S)]
    K[:k, k] = -1.0
    K[k, :k] = 1.0
    rhs = np.zeros(k + 1)
    rhs[k] = 1.0
    if np.linalg.cond(K) < 1e12:
        sol = np.linalg.solve(K, rhs)
        xs, v = sol[:k], sol[k]
        if np.any(xs <= xtol):
            return None
        x = np.zeros(n)
        x[S] = xs
        if out.size and np.any(M[out] @ x > v + ptol):
            return None
        return x / x.sum(), False
    # Degenerate support: LP for a point maximizing the smallest share on S.
    nv = k + 2                                         # x_S, v, t
    c = np.zeros(nv)
    c[-1] = -1.0
    A_eq = np.zeros((k + 1, nv))
    A_eq[:k, :k] = M[np.ix_(S, S)]
    A_eq[:k, k] = -1.0
    A_eq[k, :k] = 1.0
    b_eq = rhs
    rows = [np.concatenate([-np.eye(k), np.zeros((k, 1)), np.ones((k, 1))], axis=1)]  # t <= x_i
    b = [np.zeros(k)]
    if out.size:
        rows.append(np.concatenate([M[np.ix_(out, S)], -np.ones((out.size, 1)),
                                    np.zeros((out.size, 1))], axis=1))
        b.append(ptol * np.ones(out.size))
    res = _linprog(c, A_ub=np.vstack(rows), b_ub=np.concatenate(b), A_eq=A_eq, b_eq=b_eq,
                   bounds=[(0, None)] * k + [(None, None), (None, 1.0)])
    if res.status != 0 or res.x[-1] <= xtol:
        return None
    x = np.zeros(n)
    x[S] = np.clip(res.x[:k], 0.0, None)
    return x / x.sum(), True


def symmetric_nash_support_enumeration(M, *, max_strategies: int = 14,
                                       tol: float = 1e-9) -> list:
    """All symmetric Nash equilibria of the symmetric game ``M`` by support enumeration.

    For every support ``S`` it solves ``M_SS x = v 1, 1'x = 1`` and keeps
    solutions with ``x > 0`` on ``S`` and no profitable deviation outside
    ``S``. Exact for nondegenerate games. For a singular support system (e.g.
    duplicated strategies, payoff ties) a continuum of equilibria may exist;
    one representative per support is returned (LP maximizing the smallest
    share) with ``degenerate=True``. Cost is ``2^n`` small solves.
    """
    M = _matrix(M)
    n = M.shape[0]
    if n > max_strategies:
        raise ValueError(f"{n} strategies: support enumeration is limited to {max_strategies}; "
                         "use symmetric_nash_approx or raise max_strategies")
    sc = _scale(M)
    ptol, xtol = tol * sc, 1e-9
    eqs = []
    for k in range(1, n + 1):
        for S in itertools.combinations(range(n), k):
            r = _support_equilibrium(M, S, ptol, xtol)
            if r is None:
                continue
            x, deg = r
            eqs.append(SymmetricEquilibrium(
                x=x, payoff=float(x @ M @ x), support=tuple(int(i) for i in np.flatnonzero(x > 0)),
                epsilon=exploitability(M, x), degenerate=deg, source="support_enumeration"))
    return eqs


def symmetric_nash_approx(M, *, n_starts: int = 32, seed: int = 0, method: str = "exp",
                          step: Optional[float] = None, max_iter: int = 20_000, tol: float = 1e-9,
                          polish: bool = True, dedup_tol: float = 1e-6) -> list:
    """Approximate symmetric Nash equilibria for larger games.

    Runs the replicator from the uniform population and ``n_starts - 1``
    random starts. Each end state (or, for a run that did not converge, its
    time average) is *polished*: the support system is solved on the
    candidate's support and the exact solution is kept if it is an
    equilibrium. Returns distinct candidates sorted by ``epsilon`` (their
    exploitability, always reported). Only equilibria that attract the
    replicator (or that cycling runs average to) can be found: unstable mixed
    equilibria are missed, so this is not a complete enumeration.
    """
    M = _matrix(M)
    n = M.shape[0]
    sc = _scale(M)
    rng = np.random.default_rng(seed)
    starts = np.vstack([np.full((1, n), 1.0 / n), rng.dirichlet(np.ones(n), size=max(n_starts - 1, 0))])
    step = 0.1 / _range(M) if step is None else float(step)
    out = _replicator_batch(M, starts, method, step, int(max_iter), tol)
    cands = np.where(out["converged"][:, None], out["X"], out["time_average"])
    found = []
    for s, x in enumerate(cands):
        src = "replicator" if out["converged"][s] else "time_average"
        if polish:
            supp = np.flatnonzero(x > 1e-6)
            r_x = regret(M, x)
            # Also try without shares that are still dying out (clearly negative regret).
            supp2 = np.array([i for i in supp if r_x[i] > -1e-3 * _range(M)], dtype=int)
            for sp in ([supp, supp2] if supp2.size and supp2.size < supp.size else [supp]):
                r = _support_equilibrium(M, sp, tol * sc, 1e-12)
                if r is not None and exploitability(M, r[0]) <= max(exploitability(M, x), tol * sc):
                    x, src = r[0], "polished"
                    break
        eps = exploitability(M, x)
        for e in found:
            if np.abs(e.x - x).sum() <= dedup_tol:
                e.count += 1
                if eps < e.epsilon:
                    e.x, e.epsilon, e.source = x, eps, src
                    e.payoff = float(x @ M @ x)
                break
        else:
            found.append(SymmetricEquilibrium(
                x=x, payoff=float(x @ M @ x), support=tuple(int(i) for i in np.flatnonzero(x > 1e-9)),
                epsilon=eps, source=src))
    for e in found:
        e.support = tuple(int(i) for i in np.flatnonzero(e.x > 1e-9))
    found.sort(key=lambda e: (e.epsilon, -e.count))
    return found


# ---------------------------------------------------------------------------
# ESS
# ---------------------------------------------------------------------------
def _quad_min_simplex(Q, c=None, d: float = 0.0, exclude=None, exclude_tol: float = 1e-7):
    """Exact global minimum of ``z'Qz + c'z + d`` over the probability simplex.

    Enumerates the stationary points of every face (KKT points); faces with a
    singular system are covered by their sub-faces. Exponential in the
    dimension: use for small problems only. Points within ``exclude_tol`` (L1)
    of ``exclude`` are skipped. Returns (value, argmin) or (inf, None).
    """
    Q = 0.5 * (np.asarray(Q, float) + np.asarray(Q, float).T)
    n = Q.shape[0]
    c = np.zeros(n) if c is None else np.asarray(c, float)
    best, arg = np.inf, None
    for k in range(1, n + 1):
        for T in itertools.combinations(range(n), k):
            T = list(T)
            z = np.zeros(n)
            if k == 1:
                z[T[0]] = 1.0
            else:
                K = np.zeros((k + 1, k + 1))
                K[:k, :k] = 2.0 * Q[np.ix_(T, T)]
                K[:k, k] = -1.0
                K[k, :k] = 1.0
                if np.linalg.cond(K) > 1e12:
                    continue
                sol = np.linalg.solve(K, np.concatenate([-c[T], [1.0]]))
                if np.any(sol[:k] < -1e-12):
                    continue
                z[T] = np.clip(sol[:k], 0.0, None)
                z /= z.sum()
            if exclude is not None and np.abs(z - exclude).sum() <= exclude_tol:
                continue
            val = float(z @ Q @ z + c @ z + d)
            if val < best:
                best, arg = val, z
    return best, arg


@dataclass
class MutantTest:
    """Resident pure strategy s against one pure mutant j."""

    mutant: int
    first_order: float         # u(s,s) - u(j,s)
    second_order: float        # u(s,j) - u(j,j)
    status: str                # "resists" | "resists_second_order" | "neutral" | "invades"
    barrier: float             # invasion barrier: s strictly better for mutant shares < barrier


@dataclass
class ESSReport:
    x: np.ndarray
    is_nash: bool
    is_strict_nash: bool
    is_ess: Optional[bool]               # None: undetermined (too large to check exactly)
    best_reply_set: tuple
    mutants: list = field(default_factory=list)   # pure resident only
    resists_pure_mutants: Optional[bool] = None
    invasion_barrier_pure: Optional[float] = None  # min over pure mutants
    invasion_barrier: Optional[float] = None       # uniform barrier over all mixed mutants
    note: str = ""


def _pure_barrier(a: float, b: float, tol: float) -> float:
    if a > tol:
        return 1.0 if b >= 0 else a / (a - b)
    if a >= -tol:
        return 1.0 if b > tol else 0.0
    return 0.0


def ess_check(M, x, *, tol: float = 1e-9, max_enum: int = 12,
              mixed_barrier: bool = True) -> ESSReport:
    """Evolutionary stability of a pure strategy (int index) or mixed strategy ``x``.

    ESS (Maynard Smith & Price): for every mutant y != x, either
    u(x,x) > u(y,x), or u(x,x) = u(y,x) and u(x,y) > u(y,y). The check is
    against ALL mixed mutants: only alternative best replies (support inside
    the best-reply set J) matter, and stability against them is a quadratic
    condition on the simplex of J, checked exactly (eigenvalues when J is the
    support; KKT enumeration otherwise, if ``|J| <= max_enum``).

    For a pure resident ``s`` the report also lists every pure mutant with its
    invasion barrier (the largest mutant share below which ``s`` does strictly
    better), and, if ``n - 1 <= max_enum``, the uniform invasion barrier
    against all mixed mutants: a coalition of mutants that do well against
    each other can invade at a smaller share than any single mutant.
    Payoff ties are judged with ``tol`` (relative to the payoff scale).
    """
    M = _matrix(M)
    n = M.shape[0]
    sc = _scale(M)
    atol = tol * sc
    pure = isinstance(x, (int, np.integer))
    if pure:
        s = int(x)
        if not 0 <= s < n:
            raise ValueError("strategy index out of range")
        xv = np.zeros(n)
        xv[s] = 1.0
    else:
        xv = _mixture(x, n)
        if np.count_nonzero(xv > 1 - 1e-12) == 1:
            pure, s = True, int(np.argmax(xv))
    f = M @ xv
    fbar = float(xv @ f)
    eps = float(f.max() - fbar)
    J = np.flatnonzero(f >= f.max() - atol)
    supp = np.flatnonzero(xv > 1e-12)
    is_nash = eps <= atol
    rep = ESSReport(x=xv, is_nash=is_nash, is_strict_nash=False, is_ess=False,
                    best_reply_set=tuple(int(j) for j in J))
    if pure:
        others = [j for j in range(n) if j != s]
        for j in others:
            a = M[s, s] - M[j, s]
            b = M[s, j] - M[j, j]
            if a > atol:
                st = "resists"
            elif a >= -atol:
                st = "resists_second_order" if b > atol else ("neutral" if b >= -atol else "invades")
            else:
                st = "invades"
            rep.mutants.append(MutantTest(j, float(a), float(b), st, _pure_barrier(a, b, atol)))
        rep.resists_pure_mutants = all(m.status.startswith("resists") for m in rep.mutants)
        rep.invasion_barrier_pure = min((m.barrier for m in rep.mutants), default=1.0)
        rep.is_strict_nash = is_nash and all(m.first_order > atol for m in rep.mutants)
    if not is_nash:
        rep.note = "not a symmetric Nash equilibrium"
        if pure:
            rep.invasion_barrier = 0.0
        return rep
    if len(J) == 1:
        rep.is_strict_nash = True
        rep.is_ess = True
    elif pure:
        Jo = [j for j in J if j != s]
        if len(Jo) > max_enum:
            rep.is_ess = None
            rep.note = f"{len(Jo)} alternative best replies: too many for the exact check"
        else:
            # b(z) = u(s,z) - u(z,z) = z'Bz with B[i,j] = M[s,j] - M[i,j] on the alternative best replies.
            B = M[s, Jo][None, :] - M[np.ix_(Jo, Jo)]
            val, _ = _quad_min_simplex(B)
            rep.is_ess = bool(val > atol)
            if not rep.is_ess:
                rep.note = "an alternative best reply does at least as well against itself"
    else:
        Mj = 0.5 * (M[np.ix_(J, J)] + M[np.ix_(J, J)].T)
        k = len(J)
        W = np.linalg.svd(np.ones((1, k)))[2][1:].T       # basis of {w: sum w = 0}
        lam = float(np.linalg.eigvalsh(W.T @ Mj @ W).max())
        if lam < -atol:
            rep.is_ess = True
        elif set(J.tolist()) == set(supp.tolist()):
            rep.is_ess = False
            rep.note = "payoff form not negative definite on the support's tangent space"
        elif k > max_enum:
            rep.is_ess = None
            rep.note = f"best-reply set of size {k}: too large for the exact check"
        else:
            xj = xv[J]
            # max over y in simplex(J), y != x, of (y-x)' Mj (y-x)  ==  -min of -(...)
            Q = -Mj
            cvec = 2.0 * Mj @ xj
            d = -float(xj @ Mj @ xj)
            val, _ = _quad_min_simplex(Q, cvec, d, exclude=xj)
            rep.is_ess = bool(-val < -atol)
            if not rep.is_ess:
                rep.note = "an alternative best reply invades"
    if pure:
        if not rep.is_ess:
            rep.invasion_barrier = 0.0 if rep.is_ess is False else None
        elif not mixed_barrier or n - 1 > max_enum:
            rep.note = (rep.note + "; " if rep.note else "") + "mixed-mutant barrier not computed"
        else:
            rep.invasion_barrier = _uniform_barrier(M, s)
    return rep


def _uniform_barrier(M: np.ndarray, s: int, iters: int = 60) -> float:
    """Uniform invasion barrier of pure ESS s against all mixed mutants (bisection)."""
    O = [j for j in range(M.shape[0]) if j != s]
    if not O:
        return 1.0
    Moo = M[np.ix_(O, O)]

    def resists(eps: float) -> bool:
        Q = -eps * Moo
        c = -(1 - eps) * M[O, s] + eps * M[s, O]
        val, _ = _quad_min_simplex(Q, c, (1 - eps) * M[s, s])
        return val > 0

    if resists(1.0):
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if resists(mid):
            lo = mid
        else:
            hi = mid
    return lo


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------
@dataclass
class BootstrapResult:
    estimate: np.ndarray       # statistic on the original data
    replicates: np.ndarray     # [n_boot, ...]
    se: np.ndarray
    ci_low: np.ndarray
    ci_high: np.ndarray
    ci_level: float
    method: str
    n_boot: int
    n_units: int
    n_invalid: int             # replicates where the statistic failed or was non-finite


def bootstrap(statistic: Callable, *data, axis: int = 0, n_boot: int = 2000, seed: int = 0,
              ci_level: float = 0.95, method: str = "percentile", strata=None,
              on_error: str = "raise") -> BootstrapResult:
    """Nonparametric bootstrap over units.

    Every array in ``data`` is resampled with replacement along ``axis`` with
    the SAME indices (paired data stay paired), and ``statistic(*resampled)``
    is recomputed. Units are whatever lie along ``axis``: opponents (for
    opponent-level intervals), matches or seeds (simulation-level), dialogues.
    For per-match meta-game data ``[N, N, n_matches]`` under common random
    numbers, resample ``axis=2`` so every pairing gets the same match draws.

    ``strata``: optional labels along ``axis``; units are resampled within
    each stratum. ``method``: ``"percentile"``, ``"basic"`` or ``"bca"``
    (bias-corrected and accelerated; jackknife over units). With
    ``on_error="nan"`` a failing replicate is recorded as NaN and counted.
    """
    if not data:
        raise ValueError("no data")
    arrs = [np.asarray(d) for d in data]
    n_units = arrs[0].shape[axis]
    if any(a.shape[axis] != n_units for a in arrs):
        raise ValueError("all data arrays must have the same length along axis")
    if n_units < 2:
        raise ValueError("need at least 2 units")
    if method not in ("percentile", "basic", "bca"):
        raise ValueError("method must be percentile, basic or bca")
    rng = np.random.default_rng(seed)
    est = np.asarray(statistic(*arrs), dtype=np.float64)
    if strata is None:
        idx = rng.integers(0, n_units, size=(n_boot, n_units))
    else:
        strata = np.asarray(strata)
        if strata.shape != (n_units,):
            raise ValueError("strata must have one label per unit")
        idx = np.empty((n_boot, n_units), dtype=np.int64)
        for lab in np.unique(strata):
            pos = np.flatnonzero(strata == lab)
            idx[:, pos] = rng.choice(pos, size=(n_boot, pos.size), replace=True)

    def _eval(ix):
        try:
            v = np.asarray(statistic(*[np.take(a, ix, axis=axis) for a in arrs]), dtype=np.float64)
            if v.shape != est.shape:
                raise ValueError("statistic changed shape across replicates")
            return v
        except Exception:
            if on_error == "nan":
                return np.full(est.shape, np.nan)
            raise

    reps = np.array([_eval(ix) for ix in idx])
    bad = ~np.isfinite(reps).reshape(n_boot, -1).all(axis=1)
    alpha = 1.0 - ci_level
    se = np.nanstd(reps, axis=0, ddof=1)
    if method == "percentile":
        lo = np.nanquantile(reps, alpha / 2, axis=0)
        hi = np.nanquantile(reps, 1 - alpha / 2, axis=0)
    elif method == "basic":
        lo = 2 * est - np.nanquantile(reps, 1 - alpha / 2, axis=0)
        hi = 2 * est - np.nanquantile(reps, alpha / 2, axis=0)
    else:
        good = reps[~bad]
        prop = ((good < est).sum(axis=0) + 0.5 * (good == est).sum(axis=0)) / max(len(good), 1)
        z0 = norm.ppf(np.clip(prop, 1e-12, 1 - 1e-12))
        jack = np.array([_eval(np.delete(np.arange(n_units), i)) for i in range(n_units)])
        dj = np.nanmean(jack, axis=0) - jack
        den = 6.0 * np.power(np.nansum(dj ** 2, axis=0), 1.5)
        acc = np.where(den > 0, np.nansum(dj ** 3, axis=0) / np.where(den > 0, den, 1.0), 0.0)
        zl, zh = norm.ppf(alpha / 2), norm.ppf(1 - alpha / 2)
        a1 = norm.cdf(z0 + (z0 + zl) / (1 - acc * (z0 + zl)))
        a2 = norm.cdf(z0 + (z0 + zh) / (1 - acc * (z0 + zh)))
        flat_good = good.reshape(len(good), -1)
        a1f, a2f = np.ravel(a1), np.ravel(a2)
        lo = np.array([np.quantile(flat_good[:, j], a1f[j]) for j in range(flat_good.shape[1])])
        hi = np.array([np.quantile(flat_good[:, j], a2f[j]) for j in range(flat_good.shape[1])])
        lo, hi = lo.reshape(est.shape), hi.reshape(est.shape)
    return BootstrapResult(estimate=est, replicates=reps, se=se, ci_low=np.asarray(lo),
                           ci_high=np.asarray(hi), ci_level=ci_level, method=method,
                           n_boot=n_boot, n_units=n_units, n_invalid=int(bad.sum()))
