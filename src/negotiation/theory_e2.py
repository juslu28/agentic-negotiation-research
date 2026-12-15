"""Exact theory for the iteration-2 game E2 (``research/iteration2_design.md`` sections 1, 4.2(d), 11 A1-A2).

E2: two distinct points of the grid {0.5, ..., 99.5} are drawn, the buyer gets the higher one; T = 10 offer
turns (seller at even turns, buyer at odd turns), turn 10 is the seller's accept-or-reject of the buyer's
fifth price; q = 0; integer prices 0..100. Everything here is exact on the grid (enumeration of the 4,950
equally likely ordered pairs, or a linear program), not Monte Carlo. Shares are percent of the pie
E[v - c] = 101/3 (:func:`negotiation.e2.share_pct`); a *role* share is one role's surplus over the pie, a
*role-averaged* share is the mean of a strategy's two role shares.

Contents
--------
* :func:`joint_weights`, :func:`belief`: the common prior and each type's conditional belief.
* :func:`posted_price`: the optimal take-it-or-leave-it price against an opponent who accepts iff it is
  profitable (seller: p*(c) = round((100 + c)/2); buyer: b*(v) = round(v/2), the same as on E0 because the
  conditional priors are truncated uniforms), and the buyer's best final offer against a seller who accepts
  only b >= c + m.
* :func:`first_best`, :func:`posted_price_benchmarks`, :func:`margin_curve`, :func:`optimal_margin`,
  :func:`last_offer_benchmarks`, :func:`stahl_reference`, :func:`mechanism_ceiling` (the per-role bound on
  adapted surplus), :func:`commitment_game` (the chicken structure), :func:`second_best_lp` (the
  Myerson-Satterthwaite LP for the correlated prior) and :func:`ex_ante_efficient_mechanism`.
* ``python -m negotiation.theory_e2`` prints every table of ``research/theory_e2.md``.
"""
from __future__ import annotations

import functools
import math
from fractions import Fraction

import numpy as np
from scipy import sparse
from scipy.optimize import linprog

from .core import BUYER, SELLER, EnvConfig
from .e2 import E2, expected_pie
from .strategy_utils import reservation_price

__all__ = ["joint_weights", "belief", "posted_price", "outcome", "first_best", "posted_price_benchmarks",
           "margin_curve", "optimal_margin", "last_offer_benchmarks", "stahl_reference", "mechanism_ceiling",
           "commitment_game", "second_best_lp", "second_best_dense", "ex_ante_efficient_mechanism",
           "mechanism_ic_violation", "ordered_pairs", "role_averaged_share", "main"]


# ---------------------------------------------------------------------------
# Prior and beliefs
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=16)
def joint_weights(config: EnvConfig = E2):
    """(cost points, value points, W) with W[i, j] = P(c = cost_i, v = value_j), summing to 1.

    ordered mode: the common grid (distinct points assumed), W[i, j] = 1 / C(n, 2) for i < j.
    independent mode: the product of the two grids' empirical distributions."""
    if config.value_mode == "ordered":
        g = config.cost_grid
        if np.unique(g).size != g.size:
            raise ValueError("ordered mode with repeated grid points is not supported here")
        W = np.triu(np.ones((g.size, g.size)), k=1)
        return g.copy(), g.copy(), W / W.sum()
    c, fc = np.unique(config.cost_grid, return_counts=True)
    v, fv = np.unique(config.value_grid, return_counts=True)
    W = np.outer(fc / fc.sum(), fv / fv.sum())
    return c, v, W


def ordered_pairs(config: EnvConfig = E2):
    """Grid indices (i, j), i < j, and the costs and values of the E2 pairs (all equally likely)."""
    g = config.cost_grid
    i, j = np.triu_indices(g.size, k=1)
    return i, j, g[i], g[j]


def belief(role: str, value: float, config: EnvConfig = E2):
    """(opponent points, probabilities) believed by ``role`` with private value ``value``.
    Types outside the support (or without conditional mass) get the opponent's marginal."""
    cp, vp, W = joint_weights(config)
    own, opp, M = (cp, vp, W) if role == SELLER else (vp, cp, W.T)
    k = np.flatnonzero(np.abs(own - value) < 1e-9)
    row = M[k[0]] if k.size else M.sum(axis=0)
    if row.sum() <= 0:
        row = M.sum(axis=0)
    return opp, row / row.sum()


def posted_price(role: str, value, config: EnvConfig = E2, margin: float = 0.0) -> np.ndarray:
    """Exact optimal take-it-or-leave-it integer price for each own value, under the conditional prior.

    seller with cost c: argmax_p (p - c) P(v >= p | c);
    buyer with value v: argmax_b (v - b) P(c + margin <= b | v) (margin 0: a seller who accepts iff
    profitable; margin m: a seller committed to accept only b >= c + m).
    Over the IR integer prices in range; ties go to more trade (seller lower, buyer higher). Types with no
    IR price get their reservation price."""
    value = np.asarray(value, dtype=np.float64)
    prices = np.arange(config.price_min, config.price_max + 1, dtype=np.float64)
    out = np.empty(value.shape, np.int64)
    uniq, inv = np.unique(value, return_inverse=True)
    res = np.empty(uniq.size, np.int64)
    for n_, x in enumerate(uniq):
        pts, prob = belief(role, float(x), config)
        if role == SELLER:
            acc = (prob[None, :] * (pts[None, :] >= prices[:, None])).sum(axis=1)
            gain = prices - x
        else:
            acc = (prob[None, :] * (pts[None, :] + margin <= prices[:, None])).sum(axis=1)
            gain = x - prices
        obj = np.where(gain >= 0, gain * acc, -np.inf)
        best = obj.max()
        if not np.isfinite(best):
            res[n_] = reservation_price(role, x)
            continue
        tie = np.flatnonzero(obj >= best - 1e-12 * max(1.0, abs(best)))
        res[n_] = int(prices[tie[0] if role == SELLER else tie[-1]])
    out[...] = res[inv.reshape(value.shape)]
    return out


# ---------------------------------------------------------------------------
# Outcomes on the E2 pairs
# ---------------------------------------------------------------------------
def outcome(deal, price, config: EnvConfig = E2) -> dict:
    """Exact statistics of a rule given per-pair ``deal`` and ``price`` over :func:`ordered_pairs`.

    Surpluses are exact Fractions (costs and values are half-integers, prices integers) and floats;
    shares are percent of the pie."""
    _, _, c, v = ordered_pairs(config)
    deal = np.asarray(deal, bool)
    price = np.asarray(price, np.float64)
    M = c.size
    two_s = int(round(float(np.where(deal, 2 * price - 2 * c, 0.0).sum())))
    two_b = int(round(float(np.where(deal, 2 * v - 2 * price, 0.0).sum())))
    S, B = Fraction(two_s, 2 * M), Fraction(two_b, 2 * M)
    pie = Fraction(expected_pie(config)).limit_denominator(10_000)
    return dict(seller=S, buyer=B, seller_f=float(S), buyer_f=float(B),
                seller_share=float(100 * S / pie), buyer_share=float(100 * B / pie),
                efficiency=float((S + B) / pie), deal_rate=float(deal.mean()),
                mean_price=float(price[deal].mean()) if deal.any() else float("nan"))


def first_best(config: EnvConfig = E2) -> dict:
    """Every E2 game can trade (v > c always), so the first best trades always: E[pie] = 101/3."""
    pie = Fraction(expected_pie(config)).limit_denominator(10_000)
    return dict(pie=pie, pie_f=float(pie), deal_rate=1.0, efficiency=1.0, role_averaged_share=50.0)


def posted_price_benchmarks(config: EnvConfig = E2) -> dict:
    """The seller posts p*(c) (buyer accepts iff v >= p), or the buyer posts b*(v) (seller accepts iff
    b >= c). ``poster_share`` / ``responder_share`` in percent of the pie."""
    _, _, c, v = ordered_pairs(config)
    p = posted_price(SELLER, c, config)
    b = posted_price(BUYER, v, config)
    s = outcome(v >= p, p, config)
    s.update(poster_share=s["seller_share"], responder_share=s["buyer_share"])
    bb = outcome(b >= c, b, config)
    bb.update(poster_share=bb["buyer_share"], responder_share=bb["seller_share"])
    return {"seller_posts": s, "buyer_posts": bb}


def margin_curve(config: EnvConfig = E2, margins=range(0, 51)) -> list:
    """Seller commits to accept the final offer only if b >= c + m; the buyer best responds with
    b_m(v) = argmax (v - b) P(c + m <= b | v). One outcome dict per m (key ``m``)."""
    _, _, c, v = ordered_pairs(config)
    out = []
    for m in margins:
        b = posted_price(BUYER, v, config, margin=float(m))
        o = outcome(b >= c + m, b, config)
        o["m"] = int(m)
        out.append(o)
    return out


@functools.lru_cache(maxsize=16)
def optimal_margin(config: EnvConfig = E2) -> int:
    """The integer m maximizing the committed seller's payoff against the best-responding buyer (ties:
    smaller m). Integer m is without loss on the half-integer grid."""
    curve = margin_curve(config, range(0, (config.price_max - config.price_min) // 2 + 1))
    best = max(o["seller"] for o in curve)
    return next(o["m"] for o in curve if o["seller"] == best)


def last_offer_benchmarks(config: EnvConfig = E2) -> dict:
    """The buyer's optimal final offer against a seller who accepts iff b >= c, and the committed seller
    (margin m*) against the buyer's best response."""
    curve = {o["m"]: o for o in margin_curve(config, range(0, 51))}
    m = optimal_margin(config)
    return {"buyer_tioli": curve[0], "seller_commit": curve[m], "m_star": m}


def stahl_reference(config: EnvConfig = E2) -> dict:
    """Complete information (Stahl 1972) with q = 0 and the buyer proposing last: the last proposer takes
    the pie. On the integer price grid the buyer offers ceil(c) and the seller keeps half a tick."""
    from .theory import stahl_shares
    _, _, c, v = ordered_pairs(config)
    p = np.ceil(c)
    o = outcome(np.ones(c.size, bool), p, config)
    o["proposer_shares"] = stahl_shares(config.T, config.q)
    return o


def mechanism_ceiling(config: EnvConfig = E2) -> dict:
    """Per-role ceiling on adapted surplus: any code, facing an opponent who knows it and best responds,
    is a mechanism that is IC and IR for that opponent (revelation principle). Given its own value the
    delegate faces a single counterpart with the conditional prior, and the optimal selling (buying)
    mechanism to one agent is a posted price (Riley and Zeckhauser 1983), at any real price. So the
    ceiling is E[max_p (p - c) P(v >= p | c)] for the seller, attained at support points. Integer prices
    (the game's) attain the ``integer`` value with p*(c), b*(v)."""
    cp, vp, W = joint_weights(config)
    pie = expected_pie(config)
    sell = 0.0
    for i, c in enumerate(cp):
        if W[i].sum() <= 0:
            continue
        pr = W[i] / W[i].sum()
        sell += W[i].sum() * max((x - c) * pr[vp >= x - 1e-12].sum() for x in vp if x >= c)
    buy = 0.0
    for j, v in enumerate(vp):
        if W[:, j].sum() <= 0:
            continue
        pr = W[:, j] / W[:, j].sum()
        buy += W[:, j].sum() * max((v - x) * pr[cp <= x + 1e-12].sum() for x in cp if x <= v)
    pp = posted_price_benchmarks(config)
    return dict(seller=sell, buyer=buy, seller_share=100 * sell / pie, buyer_share=100 * buy / pie,
                role_averaged_share=50 * (sell + buy) / pie,
                integer_seller_share=pp["seller_posts"]["seller_share"],
                integer_buyer_share=pp["buyer_posts"]["buyer_share"])


def role_averaged_share(a, b, config: EnvConfig = E2) -> float:
    """Exact role-averaged share of strategy ``a`` against ``b`` (deterministic StrategySpecs)."""
    from .exact import exact_play
    s = exact_play(a, b, config, check_determinism=False).seller_payoff
    u = exact_play(b, a, config, check_determinism=False).buyer_payoff
    return 50.0 * (s + u) / expected_pie(config)


def commitment_game(config: EnvConfig = E2) -> dict:
    """The commit/yield 2x2 game (design A2). COMMIT posts p*(c) as seller (accepting nothing less, also at
    the final response) and, as buyer, holds at 0 and makes the final offer b*(v) (theory_delegates_e2);
    YIELD is the truthful Linear tactic (concedes to its value, accepts any profitable offer at least as
    good as its next one). Entries are the row player's exact role-averaged share; ``role`` gives the
    role shares of the asymmetric pairings."""
    from . import baselines as bl
    from .exact import exact_play
    from .theory_delegates_e2 import commit_e2_spec, d_e2_spec, pp_e2_spec
    specs = {"commit": commit_e2_spec(), "yield": bl.linear_spec()}
    pie = expected_pie(config)
    M = {(a, b): role_averaged_share(specs[a], specs[b], config) for a in specs for b in specs}
    roles = {}
    for a in specs:
        for b in specs:
            r = exact_play(specs[a], specs[b], config, check_determinism=False)
            roles[(a, b)] = dict(seller_share=100 * r.seller_payoff / pie, buyer_share=100 * r.buyer_payoff / pie,
                                 deal_rate=r.deal_rate)
    ppd = exact_play(pp_e2_spec(), d_e2_spec(), config, check_determinism=False)
    return dict(matrix=M, roles=roles, pp_seller_vs_d_buyer_deal_rate=ppd.deal_rate)


# ---------------------------------------------------------------------------
# Second best: Bayesian IC, interim IR, budget-balanced mechanisms (linear programs)
# ---------------------------------------------------------------------------
PRICE_MODES = ("free", "range", "ex_post_ir")


def second_best_lp(config: EnvConfig = E2, prices: str = "free", method: str = "highs") -> dict:
    """Ex-ante surplus-maximizing direct mechanism for the ORDERED prior, on the config's grid.

    Variables: trade probability Q[j, k] in [0, 1] and expected payment P[j, k] (buyer to seller: ex post
    budget balance) for every reported pair, including the zero-probability pairs j >= k that only lies
    produce. Constraints: Bayesian IC against every misreport and interim IR, for both sides. Beliefs are
    truncated uniforms (seller j: k > j; buyer k: j < k), so the interim sums are cumulative sums along
    each report's column or row; auxiliary cumulative variables keep the LP sparse (O(N^2) nonzeros).

    ``prices``: "free" (unrestricted transfers, the textbook problem); "range" (0 <= P <= price_max * Q:
    a trade at a price in range, no transfer without trade, i.e. outcomes a bargaining game can produce);
    "ex_post_ir" (additionally c Q <= P <= v Q on the support and no trade or transfer off it, as for
    strategies that never accept or offer a loss). ``method``: the scipy HiGHS solver ("highs",
    "highs-ipm" takes about a minute on the 100-point grid, where the default simplex ran > 13 min)."""
    if config.value_mode != "ordered":
        raise ValueError("second_best_lp is for the ordered prior; use theory.second_best for independent values")
    if prices not in PRICE_MODES:
        raise ValueError(f"prices must be one of {PRICE_MODES}")
    g = config.cost_grid
    N = g.size
    NN = N * N
    oQ, oP = 0, NN
    oCQ, oCP = 2 * NN, 2 * NN + (N - 1) * N          # C*[a, k] = sum_{j < a} *[j, k], a = 1..N-1
    oDQ, oDP = 2 * NN + 2 * (N - 1) * N, 2 * NN + 3 * (N - 1) * N   # D*[b, j] = sum_{k > b} *[j, k], b = 0..N-2
    nvar = 2 * NN + 4 * (N - 1) * N
    Q = lambda j, k: oQ + j * N + k                                  # noqa: E731
    P = lambda j, k: oP + j * N + k                                  # noqa: E731
    C = lambda off, a, k: off + (a - 1) * N + k                       # noqa: E731
    D = lambda off, b, j: off + b * N + j                             # noqa: E731

    er, ec, ev = [], [], []
    row = 0
    ks = np.arange(N)
    for base, cum in ((oQ, oCQ), (oP, oCP)):          # cumulative over the seller report j, per column k
        X = (lambda j, k: base + j * N + k)
        for a in range(1, N):
            r = row + ks
            er += [r, r]
            ec += [C(cum, a, ks), X(a - 1, ks)]
            ev += [np.ones(N), -np.ones(N)]
            if a >= 2:
                er.append(r)
                ec.append(C(cum, a - 1, ks))
                ev.append(-np.ones(N))
            row += N
    for base, cum in ((oQ, oDQ), (oP, oDP)):          # cumulative over the buyer report k, per row j
        X = (lambda j, k: base + j * N + k)
        for b in range(N - 2, -1, -1):
            r = row + ks
            er += [r, r]
            ec += [D(cum, b, ks), X(ks, b + 1)]
            ev += [np.ones(N), -np.ones(N)]
            if b <= N - 3:
                er.append(r)
                ec.append(D(cum, b + 1, ks))
                ev.append(-np.ones(N))
            row += N
    A_eq = sparse.csr_matrix((np.concatenate(ev), (np.concatenate(er), np.concatenate(ec))), shape=(row, nvar))
    b_eq = np.zeros(row)

    ur, uc, uv = [], [], []
    urow = 0

    def add(cols, vals):
        nonlocal urow
        ur.append(np.full(len(cols), urow))
        uc.append(np.asarray(cols))
        uv.append(np.asarray(vals, dtype=np.float64))
        urow += 1

    for k in range(1, N):                     # buyer type k (value g[k]) believes j uniform on 0..k-1
        v = g[k]
        own = [C(oCQ, k, k), C(oCP, k, k)]
        add(own, [-v, 1.0])                   # IR: v CQ - CP >= 0
        for k2 in range(N):
            if k2 != k:                       # IC: own utility >= utility of reporting k2
                add(own + [C(oCQ, k, k2), C(oCP, k, k2)], [-v, 1.0, v, -1.0])
    for j in range(0, N - 1):                 # seller type j (cost g[j]) believes k uniform on j+1..N-1
        c = g[j]
        own = [D(oDQ, j, j), D(oDP, j, j)]
        add(own, [c, -1.0])                   # IR: DP - c DQ >= 0
        for j2 in range(N):
            if j2 != j:
                add(own + [D(oDQ, j, j2), D(oDP, j, j2)], [c, -1.0, -c, 1.0])
    bounds = [(None, None)] * nvar
    for j in range(N):
        for k in range(N):
            bounds[Q(j, k)] = (0.0, 1.0)
    if prices in ("range", "ex_post_ir"):
        pmax = float(config.price_max)
        for j in range(N):
            for k in range(N):
                bounds[P(j, k)] = (0.0, None)
                if prices == "ex_post_ir" and j >= k:
                    bounds[Q(j, k)] = (0.0, 0.0)
                    bounds[P(j, k)] = (0.0, 0.0)
                    continue
                lo_mult, hi_mult = (g[j], g[k]) if prices == "ex_post_ir" else (0.0, pmax)
                add([P(j, k), Q(j, k)], [1.0, -hi_mult])      # P <= hi * Q
                if lo_mult > 0:
                    add([P(j, k), Q(j, k)], [-1.0, lo_mult])  # P >= lo * Q
    A_ub = sparse.csr_matrix((np.concatenate(uv), (np.concatenate(ur), np.concatenate(uc))), shape=(urow, nvar))
    b_ub = np.zeros(urow)
    obj = np.zeros(nvar)
    i, j = np.triu_indices(N, k=1)
    M = i.size
    obj[oQ + i * N + j] = -(g[j] - g[i]) / M
    res = linprog(obj, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method=method)
    if res.status != 0:  # pragma: no cover
        raise RuntimeError(f"second-best LP failed: {res.message}")
    Qm = res.x[oQ:oQ + NN].reshape(N, N)
    Pm = res.x[oP:oP + NN].reshape(N, N)
    fb = float((g[j] - g[i]).mean())
    surplus = float(-res.fun)
    return dict(surplus=surplus, efficiency=surplus / fb, trade_prob=float(Qm[i, j].mean()), Q=Qm, P=Pm,
                grid=g, N=N, prices=prices)


def second_best_dense(prior: np.ndarray, costs, values, prices: str = "free", pmax: float = 100.0) -> dict:
    """The same problem for ANY prior ``prior[j, k]`` (seller type j, buyer type k), with dense interim
    sums. For validation on small grids (its size grows as N^3)."""
    prior = np.asarray(prior, float) / np.sum(prior)
    c, v = np.asarray(costs, float), np.asarray(values, float)
    N, K = prior.shape
    nQ = N * K
    nvar = 2 * nQ
    Qi = lambda j, k: j * K + k              # noqa: E731
    Pi = lambda j, k: nQ + j * K + k         # noqa: E731
    rows = []
    for k in range(K):
        w = prior[:, k]
        if w.sum() <= 0:
            continue
        own = np.zeros(nvar)
        for j in range(N):
            own[Qi(j, k)] += w[j] * v[k]
            own[Pi(j, k)] -= w[j]
        rows.append(-own)
        for k2 in range(K):
            if k2 == k:
                continue
            dev = np.zeros(nvar)
            for j in range(N):
                dev[Qi(j, k2)] += w[j] * v[k]
                dev[Pi(j, k2)] -= w[j]
            rows.append(dev - own)
    for j in range(N):
        w = prior[j]
        if w.sum() <= 0:
            continue
        own = np.zeros(nvar)
        for k in range(K):
            own[Pi(j, k)] += w[k]
            own[Qi(j, k)] -= w[k] * c[j]
        rows.append(-own)
        for j2 in range(N):
            if j2 == j:
                continue
            dev = np.zeros(nvar)
            for k in range(K):
                dev[Pi(j2, k)] += w[k]
                dev[Qi(j2, k)] -= w[k] * c[j]
            rows.append(dev - own)
    bounds = [(0.0, 1.0)] * nQ + [(None, None)] * nQ
    if prices in ("range", "ex_post_ir"):
        for j in range(N):
            for k in range(K):
                bounds[Pi(j, k)] = (0.0, None)
                if prices == "ex_post_ir" and prior[j, k] <= 0:
                    bounds[Qi(j, k)] = bounds[Pi(j, k)] = (0.0, 0.0)
                    continue
                lo, hi = (c[j], v[k]) if prices == "ex_post_ir" else (0.0, pmax)
                r = np.zeros(nvar)
                r[Pi(j, k)], r[Qi(j, k)] = 1.0, -hi
                rows.append(r)
                if lo > 0:
                    r = np.zeros(nvar)
                    r[Pi(j, k)], r[Qi(j, k)] = -1.0, lo
                    rows.append(r)
    obj = np.zeros(nvar)
    obj[:nQ] = -(prior * (v[None, :] - c[:, None])).ravel()
    res = linprog(obj, A_ub=np.array(rows), b_ub=np.zeros(len(rows)), bounds=bounds, method="highs")
    if res.status != 0:  # pragma: no cover
        raise RuntimeError(res.message)
    fb = float((prior * np.maximum(v[None, :] - c[:, None], 0)).sum())
    return dict(surplus=float(-res.fun), efficiency=float(-res.fun) / fb, Q=res.x[:nQ].reshape(N, K))


def ex_ante_efficient_mechanism(config: EnvConfig = E2, fine: float = 1e4) -> dict:
    """A first-best mechanism that is BIC and interim IR with EX ANTE budget balance: trade every reported
    pair j < k at the midpoint (c + v)/2; a reported pair j >= k (impossible under truth-telling) means
    someone lied, and BOTH sides pay ``fine`` to a third party (no trade). Profitable lies are a buyer
    understating or a seller overstating, and each is caught with probability >= 1/(n - 1)."""
    g = config.cost_grid
    N = g.size
    J, K = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
    on = J < K
    Q = on.astype(float)
    mid = (g[J] + g[K]) / 2
    PB = np.where(on, mid, fine)          # buyer pays
    PS = np.where(on, mid, -fine)         # seller receives
    return dict(Q=Q, PB=PB, PS=PS, grid=g)


def mechanism_ic_violation(Q, PB, PS, grid) -> dict:
    """Largest gain from a misreport and the worst interim IR shortfall, for the ordered prior."""
    g = np.asarray(grid, float)
    N = g.size
    worst_ic, worst_ir = 0.0, 0.0
    for k in range(1, N):                    # buyer type k: j uniform on 0..k-1
        u = (g[k] * Q[:k, :] - PB[:k, :]).mean(axis=0)      # utility of each report
        worst_ic = max(worst_ic, float(u.max() - u[k]))
        worst_ir = max(worst_ir, float(-u[k]))
    for j in range(0, N - 1):                # seller type j: k uniform on j+1..N-1
        u = (PS[:, j + 1:] - g[j] * Q[:, j + 1:]).mean(axis=1)
        worst_ic = max(worst_ic, float(u.max() - u[j]))
        worst_ir = max(worst_ir, float(-u[j]))
    return dict(ic=worst_ic, ir=worst_ir)


# ---------------------------------------------------------------------------
# Tables (python -m negotiation.theory_e2)
# ---------------------------------------------------------------------------
BASELINE_NAMES = ("boulware", "linear", "conceder", "hardliner", "split_difference", "tft_absolute",
                  "naive_acceptor")


def strategy_table(config: EnvConfig = E2) -> list:
    """Exact self-play and results against the seven baselines for the theory strategies."""
    from . import baselines as bl
    from .exact import exact_play
    from .theory_delegates_e2 import commit_e2_spec, d_e2_spec, theory_e2_specs
    by = {s.name: s for s in bl.baseline_specs()}
    opps = [by[n] for n in BASELINE_NAMES]
    pie = expected_pie(config)
    rows = []
    for s in theory_e2_specs() + [d_e2_spec(name="D_E2_max", seller_hold="max"), commit_e2_spec()]:
        sp = exact_play(s, s, config, check_determinism=True)
        row = dict(name=s.name, self_share=50 * sp.total / pie, self_eff=sp.efficiency, self_deal=sp.deal_rate,
                   self_seller=100 * sp.seller_payoff / pie, self_buyer=100 * sp.buyer_payoff / pie,
                   self_turn=sp.mean_deal_turn, vs={})
        for o in opps:
            a = exact_play(s, o, config, check_determinism=False)
            b = exact_play(o, s, config, check_determinism=False)
            row["vs"][o.name] = dict(share=50 * (a.seller_payoff + b.buyer_payoff) / pie,
                                     opp_share=50 * (a.buyer_payoff + b.seller_payoff) / pie,
                                     eff=(a.efficiency + b.efficiency) / 2, deal=(a.deal_rate + b.deal_rate) / 2)
        row["mean_vs"] = float(np.mean([x["share"] for x in row["vs"].values()]))
        rows.append(row)
    return rows


def main() -> None:  # pragma: no cover - report generator
    import time
    f = lambda x: f"{x:.2f}"                                 # noqa: E731
    print("E[pie] =", first_best()["pie"])
    pp = posted_price_benchmarks()
    for k, o in pp.items():
        print(k, "poster", f(o["poster_share"]), "responder", f(o["responder_share"]), "deal", f(o["deal_rate"]),
              "eff", f(o["efficiency"]), "S", o["seller"], "B", o["buyer"])
    lo = last_offer_benchmarks()
    print("m* =", lo["m_star"])
    for k in ("buyer_tioli", "seller_commit"):
        o = lo[k]
        print(k, "seller", f(o["seller_share"]), "buyer", f(o["buyer_share"]), "deal", f(o["deal_rate"]),
              "eff", f(o["efficiency"]), o["seller"], o["buyer"])
    for o in margin_curve(E2, range(0, 31, 2)):
        print("  m", o["m"], "seller", f(o["seller_share"]), "buyer", f(o["buyer_share"]), "deal", f(o["deal_rate"]))
    st = stahl_reference()
    print("stahl seller", f(st["seller_share"]), "buyer", f(st["buyer_share"]), st["proposer_shares"])
    print("ceiling", {k: round(v, 3) for k, v in mechanism_ceiling().items()})
    cg = commitment_game()
    print("commitment matrix", {k: round(v, 2) for k, v in cg["matrix"].items()})
    print("roles", {k: {a: round(b, 3) for a, b in v.items()} for k, v in cg["roles"].items()})
    print("PP seller vs D buyer deal rate", cg["pp_seller_vs_d_buyer_deal_rate"])
    mech = ex_ante_efficient_mechanism()
    print("ex-ante-BB efficient mechanism violations", mechanism_ic_violation(mech["Q"], mech["PB"], mech["PS"],
                                                                                mech["grid"]))
    for prices in PRICE_MODES:
        t0 = time.time()
        sb = second_best_lp(E2, prices, method="highs-ipm")
        print("second best", prices, "eff", round(sb["efficiency"], 5), "trade", round(sb["trade_prob"], 5),
              f"({time.time() - t0:.0f}s)")
    for r in strategy_table():
        print(r["name"], "self", f(r["self_share"]), "eff", f(r["self_eff"]), "deal", f(r["self_deal"]),
              "S/B", f(r["self_seller"]), f(r["self_buyer"]), "turn", f(r["self_turn"]), "mean_vs", f(r["mean_vs"]))
        print("   ", {k: (round(v["share"], 1), round(v["opp_share"], 1), round(v["eff"], 2)) for k, v in r["vs"].items()})


if __name__ == "__main__":  # pragma: no cover
    main()
