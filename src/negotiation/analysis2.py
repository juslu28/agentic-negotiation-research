"""Iteration-2 statistics (protocol v2 section 6): :mod:`negotiation.analysis` with v2's defaults fixed.

``negotiation.analysis`` (iteration 1, unchanged) hard-codes three strata (H_R, A_R, L_R) at 1/3, m = 0.5 price
points and three flag names, and its cluster helpers refuse other strata. This wrapper fixes v2's values:

* strata ``C_R``, ``L_R``, ``A_R``, ``H_R`` at w_s = 1/4 (C, L: families; A: authors; H: cells);
* m = 3.0 share points;
* within-cluster weights: equal for C_R, L_R and A_R; an H_R cell is 1/2 mean(A, B) + 1/2 K (mean(A, B) without K);
* the carried-by flag names of protocol v2 6.6.

Every function passes the weights and the margin to iteration 1's functions explicitly, so no call can fall
back to iteration 1's defaults. Cluster helpers take ``exclude`` (opponent names left out for one delegate:
leave-self-out on R2, protocol v2 section 1); a cluster left empty is omitted.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

from . import analysis as an

STRATA = ("C_R", "L_R", "A_R", "H_R")
C_R, L_R, A_R, H_R = STRATA
assert H_R == an.H_R
STRATUM_WEIGHTS = {s: 0.25 for s in STRATA}
WEIGHTS_NO_H = {C_R: 1 / 3, L_R: 1 / 3, A_R: 1 / 3}
MARGIN = 3.0                      # m, share points (protocol v2 6.2); never changed
ALPHA = an.ALPHA
PROJECTION_CORRELATIONS = {s: 1.0 for s in STRATA}   # F2 cluster differences stand in for R2 clusters directly
CARRIED_FLAG_NAMES = {A_R: "home advantage", H_R: "model-specific exploitation", C_R: "in-distribution only",
                      L_R: "carried by L"}

__all__ = ["STRATA", "C_R", "L_R", "A_R", "H_R", "STRATUM_WEIGHTS", "WEIGHTS_NO_H", "MARGIN", "CARRIED_FLAG_NAMES",
           "PROJECTION_CORRELATIONS", "stratified_contrast", "decide", "power_projection", "skew_projection",
           "cluster_bootstrap", "dirichlet_reweighting", "leave_one_cluster_out", "carried_by", "robust_positive",
           "method_level", "delta_clean", "within_cluster_weights", "cluster_values", "opponent_weights", "pool_value"]


def _w(weights) -> dict:
    return dict(STRATUM_WEIGHTS if weights is None else weights)


def stratified_contrast(x, weights=None, alpha: float = ALPHA, margin: float = MARGIN) -> dict:
    return an.stratified_contrast(x, weights=_w(weights), alpha=alpha, margin=margin)


def decide(ci, margin: float = MARGIN, p_no_advantage_at_0=None, false_superior_rate=None) -> dict:
    return an.decide(ci, margin=margin, p_no_advantage_at_0=p_no_advantage_at_0, false_superior_rate=false_superior_rate)


def power_projection(plugin_sd, cluster_sizes, *, seed: int, runs: int = an.POWER_RUNS, weights=None,
                     correlations=None, margin: float = MARGIN) -> dict:
    return an.power_projection(plugin_sd, cluster_sizes, seed=seed, runs=runs, margin=margin, weights=_w(weights),
                               correlations=dict(PROJECTION_CORRELATIONS if correlations is None else correlations))


def skew_projection(centered, cluster_sizes, *, seed: int, runs: int = an.POWER_RUNS, weights=None,
                    correlations=None, margin: float = MARGIN) -> dict:
    return an.skew_projection(centered, cluster_sizes, seed=seed, runs=runs, margin=margin, weights=_w(weights),
                              correlations=dict(PROJECTION_CORRELATIONS if correlations is None else correlations))


def cluster_bootstrap(x, weights=None, B: int = an.BOOTSTRAP_REPLICATES, seed: int = 0) -> dict:
    return an.cluster_bootstrap(x, weights=_w(weights), B=B, seed=seed)


def dirichlet_reweighting(x, weights=None, draws: int = an.DIRICHLET_DRAWS, seed: int = 0) -> dict:
    return an.dirichlet_reweighting(x, weights=_w(weights), draws=draws, seed=seed)


def leave_one_cluster_out(x_by_cluster: Mapping, stratum: str, weights=None, margin: float = MARGIN) -> dict:
    """Delta with each cluster of ``stratum`` left out in turn (v2 weights and margin)."""
    rows = []
    for c in sorted(x_by_cluster.get(stratum, {})):
        x = {s: ({k: v for k, v in d.items() if k != c} if s == stratum else d) for s, d in x_by_cluster.items()}
        r = stratified_contrast({s: d for s, d in x.items() if d}, weights=weights, margin=margin)
        rows.append(dict(left_out=c, estimate=r["estimate"], ci=r["ci"], df=r["df"], note=r["note"]))
    ests = [r["estimate"] for r in rows]
    return dict(stratum=stratum, rows=rows, min=min(ests) if ests else None, max=max(ests) if ests else None)


def carried_by(x, verdict: str, weights=None) -> dict:
    """The 'carried by stratum s' check of v1 10.3 on v2's strata (after a Superior verdict only). Condition 1:
    Delta_s minus the equally weighted mean of the other strata has a lower bound > 0; condition 2: Delta without s
    (the others equally weighted) has a lower bound <= 0. Both: the v2 flag name; condition 2 alone:
    'not established without s'."""
    if verdict != "Superior":
        return dict(checked=False, reason=f"checked only after a Superior verdict (verdict: {verdict})", flags=[])
    xs = an._as_strata(x)
    present = [s for s in _w(weights) if s in xs]
    out, flags = {}, []
    for s in present:
        others = [o for o in present if o != s]
        if not others:
            continue
        c1 = an.linear_combination(xs, {s: 1.0, **{o: -1.0 / len(others) for o in others}})
        c2 = an.linear_combination(xs, {o: 1.0 / len(others) for o in others})
        cond1 = None if math.isnan(c1["ci"][0]) else bool(c1["ci"][0] > 0)
        cond2 = None if math.isnan(c2["ci"][0]) else bool(c2["ci"][0] <= 0)
        flag = CARRIED_FLAG_NAMES[s] if (cond1 and cond2) else an.not_established(s) if cond2 else None
        if flag:
            flags.append(flag)
        out[s] = dict(condition1=cond1, condition2=cond2, flag=flag, stratum_minus_others=c1, without_stratum=c2)
    return dict(checked=True, strata=out, flags=flags)


def robust_positive(verdict: str, stratum_estimates: Mapping) -> bool:
    """A Superior verdict with positive point estimates in all four strata."""
    return bool(verdict == "Superior" and all(stratum_estimates.get(s) is not None and stratum_estimates[s] > 0
                                              for s in STRATA))


def method_level(a_star, winners, weights=None) -> dict:
    return an.method_level(a_star, winners, weights=_w(weights))


def delta_clean(k_diffs, l_diffs, margin: float = MARGIN) -> dict:
    """Delta_clean on the unseen-design part, L_R and the H_R K variants (1/2 each; protocol v2 6.6)."""
    x = {k: list(v) for k, v in (("K", k_diffs), (L_R, l_diffs)) if len(v)}
    res = an.stratified_contrast(x, weights={"K": 0.5, L_R: 0.5}, margin=margin)
    res["definition"] = "1/2 x mean over H_R cells of the K-variant difference + 1/2 x Delta_L"
    return res


def within_cluster_weights(members, stratum: str) -> dict:
    """Equal weights in C_R, L_R and A_R; an H_R cell is 1/2 mean(A, B) + 1/2 K (iteration 1's rule)."""
    if stratum not in STRATA:
        raise ValueError(f"unknown stratum {stratum!r}: v2 strata are {STRATA}")
    return an.within_cluster_weights(members, stratum)


def _clusters(opponents, exclude=()) -> dict:
    out = {}
    for o in opponents:
        if o.stratum not in STRATA:
            raise ValueError(f"opponent {o.name!r}: unknown stratum {o.stratum!r}")
        if o.name not in exclude:
            out.setdefault(o.stratum, {}).setdefault(str(o.cluster), []).append(o)
    return out


def cluster_values(u: Mapping, opponents, h_variants=None, strata=None, exclude=()) -> dict:
    """{stratum: {cluster: value}} from per-opponent values; ``h_variants`` restricts H_R; ``exclude`` drops
    opponents (a cluster left empty is omitted)."""
    out = {}
    for s, cl in _clusters(opponents, exclude).items():
        if strata is not None and s not in strata:
            continue
        for c, mem in cl.items():
            if s == H_R and h_variants is not None:
                mem = [o for o in mem if o.variant in h_variants]
                if not mem:
                    continue
            out.setdefault(s, {})[c] = float(sum(w * float(u[nm]) for nm, w in within_cluster_weights(mem, s).items()))
    return out


def opponent_weights(opponents, weights=None, exclude=()) -> dict:
    """omega_r with U(d; R2) = sum_r omega_r U(d; r) (w_s / k_s times the within-cluster weight)."""
    cl, w = _clusters(opponents, exclude), _w(weights)
    present = {s: float(v) for s, v in w.items() if s in cl and float(v) != 0.0}
    tot = sum(present.values())
    out = {}
    for s, ws in present.items():
        for mem in cl[s].values():
            for nm, wt in within_cluster_weights(mem, s).items():
                out[nm] = out.get(nm, 0.0) + ws / tot / len(cl[s]) * wt
    return out


def pool_value(u: Mapping, opponents, weights=None, exclude=()) -> float:
    return float(sum(om * float(u[nm]) for nm, om in opponent_weights(opponents, weights, exclude).items()))
