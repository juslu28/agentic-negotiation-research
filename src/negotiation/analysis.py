"""Statistics of the final evaluation (protocol section 10): pure functions, no game simulation.

Everything here works on numbers that the final evaluation (:mod:`negotiation.final`) measured:
per-opponent values ``U(d; r)`` (role-averaged surplus per game, in price points), aggregated to
cluster values and then to stratified contrasts. Every random procedure takes its seed as an
argument and uses its own ``np.random.default_rng(seed)``: nothing depends on numpy's global RNG
state. t quantiles and CDFs come from ``scipy.stats`` (a project dependency).

Units and clusters (protocol 4.2, 10.1)
---------------------------------------
* ``H_R``: the 12 category x target-band cells. A cell's value is
  1/2 x mean(U vs variant A, U vs variant B) + 1/2 x U vs variant K. If K is absent for a cell (or
  was dropped), the cell's value is mean(A, B). (Generalized: the A/B part is the mean over the A/B
  variants present; a cell with only K takes K's value.)
* ``A_R``: the authors; an author's value is the mean over that author's strategies.
* ``L_R``: the families; a family's value is the mean over its instances.

Strata are weighted 1/3 each (``STRATUM_WEIGHTS``). If a stratum has no clusters at all, the
weights are renormalized equally over the present strata and the output says so.

Estimator and interval (10.1)
-----------------------------
Delta_s is the mean over the clusters of stratum s of the paired cluster differences, and
Delta = sum_s w_s Delta_s. The primary 95% interval is the stratified cluster-level t interval with
Satterthwaite degrees of freedom: Var = sum_s w_s^2 s_s^2 / k_s and
df = (sum_s w_s^2 s_s^2 / k_s)^2 / sum_s (w_s^2 s_s^2 / k_s)^2 / (k_s - 1), where s_s^2 is the
sample variance (ddof 1) of the k_s cluster differences of stratum s. :func:`linear_combination`
does this for any linear combination sum_s c_s Delta_s (used for the "carried by" conditions and
the leave-one-stratum-out estimate); with one stratum it is the one-sample t with k - 1 df.

Decision (10.2), Holm families (10.3, 10.4), method level, bootstrap, Dirichlet, Delta_clean,
"carried by", the power and skew projections, the simulation SE and the S3 ratio are documented on
their functions.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from scipy import stats as _st

__all__ = [
    "STRATA", "H_R", "A_R", "L_R", "STRATUM_WEIGHTS", "MARGIN", "ALPHA", "LOW_POWER_THRESHOLD",
    "SKEW_RATE_THRESHOLD", "PROJECTION_CORRELATIONS", "STRATEGIES_PER_AUTHOR", "INSTANCES_PER_FAMILY",
    "POWER_RUNS", "BOOTSTRAP_REPLICATES", "DIRICHLET_DRAWS", "S3_BAND", "CARRIED_FLAG_NAMES", "not_established",
    "Opponent", "t_ppf", "t_cdf", "t_sf", "one_sided_p", "two_sided_p", "linear_combination",
    "stratified_contrast", "stratum_deltas", "decide", "holm", "within_cluster_weights",
    "cluster_values", "opponent_weights", "pool_value", "cluster_differences", "delta_clean",
    "carried_by", "robust_positive", "leave_one_cluster_out", "method_level", "cluster_bootstrap",
    "dirichlet_reweighting", "projection_scales", "power_projection", "skew_projection", "skewness",
    "simulation_se", "s3_ratio",
]

STRATA = ("H_R", "A_R", "L_R")
H_R, A_R, L_R = STRATA
STRATUM_WEIGHTS = {H_R: 1.0 / 3.0, A_R: 1.0 / 3.0, L_R: 1.0 / 3.0}
MARGIN = 0.5                      # m, points (10.2); recorded in Manifest 1 and never changed
ALPHA = 0.05                      # two-sided level of every interval; each one-sided test at 2.5%
LOW_POWER_THRESHOLD = 0.8         # P(no meaningful advantage | Delta = 0) below this: "inconclusive (low-powered)"
SKEW_RATE_THRESHOLD = 0.035       # projected false-Superior rate above this: "size-sensitive (skew)"
# Power projection (10.2): intra-author correlation 0.3 (author = cluster), within-family 0.5; an
# H_R cell value is drawn directly (H_F cell means stand in for it), i.e. correlation 1.
PROJECTION_CORRELATIONS = {H_R: 1.0, A_R: 0.3, L_R: 0.5}
STRATEGIES_PER_AUTHOR = 4
INSTANCES_PER_FAMILY = 2
POWER_RUNS = 20_000
BOOTSTRAP_REPLICATES = 10_000
DIRICHLET_DRAWS = 1_000
S3_BAND = 0.02                    # S3 reported as a ratio to 2 x E0, with a +-2% band (protocol 2)
H_VARIANTS_AB = ("A", "B")
H_VARIANT_K = "K"
CARRIED_FLAG_NAMES = {H_R: "model-specific exploitation", A_R: "home advantage", L_R: "carried by L_R"}


def not_established(stratum: str) -> str:
    """The 10.3 wording when only condition 2 holds ("not established without s"; no mechanism)."""
    return f"not established without {stratum}"


# ---------------------------------------------------------------------------
# t distribution (scipy; df = inf is the normal distribution)
# ---------------------------------------------------------------------------
def t_ppf(q, df):
    """Quantile of Student's t with ``df`` degrees of freedom (array-friendly; NaN df gives NaN)."""
    return _st.t.ppf(q, df)


def t_cdf(x, df):
    return _st.t.cdf(x, df)


def t_sf(x, df):
    return _st.t.sf(x, df)


def one_sided_p(estimate: float, se: float, df: float, null: float = 0.0, alternative: str = "greater") -> float:
    """One-sided p-value from the same t distribution as the interval (10.1).

    ``alternative="greater"``: H0 Delta <= null against H1 Delta > null. ``"less"``: H0 Delta >= null
    against H1 Delta < null. With se = 0 the p-value is 0 if the estimate lies strictly on the H1 side,
    else 1."""
    if alternative not in ("greater", "less"):
        raise ValueError("alternative must be 'greater' or 'less'")
    if not (math.isfinite(estimate) and math.isfinite(se)) or (isinstance(df, float) and math.isnan(df)):
        return float("nan")
    if se == 0:
        on_h1 = estimate > null if alternative == "greater" else estimate < null
        return 0.0 if on_h1 else 1.0
    t = (estimate - null) / se
    return float(t_sf(t, df) if alternative == "greater" else t_cdf(t, df))


def two_sided_p(estimate: float, se: float, df: float, null: float = 0.0) -> float:
    """Two-sided p-value from the same t distribution (10.1)."""
    if not (math.isfinite(estimate) and math.isfinite(se)) or (isinstance(df, float) and math.isnan(df)):
        return float("nan")
    if se == 0:
        return 1.0 if estimate == null else 0.0
    return float(min(1.0, 2.0 * t_sf(abs(estimate - null) / se, df)))


# ---------------------------------------------------------------------------
# Stratified cluster-level t with Satterthwaite df (10.1)
# ---------------------------------------------------------------------------
def _as_strata(x) -> dict:
    """``{stratum: values}`` (a sequence, or ``{cluster: value}``) as float arrays; empty strata dropped.
    Clusters given as a mapping are taken in sorted cluster order."""
    out = {}
    for s, v in x.items():
        if isinstance(v, Mapping):
            v = [v[c] for c in sorted(v)]
        a = np.asarray(v, dtype=np.float64).ravel()
        if a.size:
            out[s] = a
    return out


def linear_combination(x, coef: Mapping, alpha: float = ALPHA) -> dict:
    """The stratified cluster-level t interval for L = sum_s c_s Delta_s (protocol 10.1).

    ``x``: ``{stratum: cluster differences}``; ``coef``: ``{stratum: c_s}`` (strata with c_s = 0 are
    ignored and need not be present). Var(L) = sum_s c_s^2 s_s^2 / k_s and the Satterthwaite df is
    Var^2 / sum_s (c_s^2 s_s^2 / k_s)^2 / (k_s - 1). With a single stratum this is the one-sample t
    interval with k - 1 df. A stratum with fewer than 2 clusters has no variance estimate: the
    interval is then NaN and ``note`` says why. A zero variance gives df = inf (normal quantile) and a
    degenerate interval.
    """
    xs = _as_strata(x)
    terms = {}
    for s, c in coef.items():
        c = float(c)
        if c == 0.0:
            continue
        if s not in xs:
            raise ValueError(f"stratum {s!r} has a nonzero coefficient but no clusters")
        v = xs[s]
        k = int(v.size)
        var = float(v.var(ddof=1)) if k >= 2 else float("nan")
        terms[s] = dict(k=k, coef=c, mean=float(v.mean()), sd=math.sqrt(var) if k >= 2 else float("nan"),
                        var_term=c * c * var / k if k >= 2 else float("nan"))
    if not terms:
        raise ValueError("no stratum with a nonzero coefficient")
    est = float(sum(t["coef"] * t["mean"] for t in terms.values()))
    note = None
    few = [s for s, t in terms.items() if t["k"] < 2]
    if few:
        se = df = float("nan")
        note = f"fewer than 2 clusters in {few}: the variance is not estimable"
    else:
        V = float(sum(t["var_term"] for t in terms.values()))
        se = math.sqrt(V)
        if V == 0.0:
            df = float("inf")
            note = "zero variance across clusters: df = inf, degenerate interval"
        else:
            den = sum(t["var_term"] ** 2 / (t["k"] - 1) for t in terms.values())
            df = V * V / den
    if math.isnan(se):
        lo = hi = float("nan")
    else:
        q = float(t_ppf(1.0 - alpha / 2.0, df))
        lo, hi = est - q * se, est + q * se
    return dict(estimate=est, se=se, df=df, ci=[lo, hi], alpha=alpha, p_two_sided=two_sided_p(est, se, df),
                coefficients={s: t["coef"] for s, t in terms.items()}, strata=terms, note=note)


def stratified_contrast(x, weights: Mapping | None = None, alpha: float = ALPHA, margin: float = MARGIN) -> dict:
    """Delta = sum_s w_s Delta_s with the primary interval (10.1) and the p-values of 10.1-10.2.

    ``weights`` default to 1/3 per stratum (H_R, A_R, L_R). Strata absent from ``x`` (no clusters)
    are dropped and the remaining weights renormalized (equal weights stay equal); ``note`` says so.
    One-sided p-values (each test at 2.5% matches one bound of the 95% interval):
    ``superior`` H0 Delta <= 0; ``beyond_margin`` H0 Delta <= m; ``below_margin`` H0 Delta >= m (the
    "no meaningful advantage" test); ``above_minus_margin`` H0 Delta <= -m (with ``below_margin``,
    equivalence); ``worse`` H0 Delta >= 0.
    """
    xs = _as_strata(x)
    w = dict(STRATUM_WEIGHTS if weights is None else weights)
    present = {s: float(v) for s, v in w.items() if s in xs and float(v) != 0.0}
    missing = [s for s, v in w.items() if s not in xs and float(v) != 0.0]
    if not present:
        raise ValueError("no stratum of the contrast has clusters")
    tot = sum(present.values())
    coef = {s: v / tot for s, v in present.items()}
    res = linear_combination(xs, coef, alpha)
    res["weights"] = coef
    res["missing_strata"] = missing
    if missing:
        msg = (f"strata {missing} have no clusters: weights renormalized over the present strata "
               f"({', '.join(f'{s} {v:.4f}' for s, v in coef.items())})")
        res["note"] = msg if res["note"] is None else res["note"] + "; " + msg
    est, se, df = res["estimate"], res["se"], res["df"]
    res["margin"] = margin
    res["p_one_sided"] = {
        "superior": one_sided_p(est, se, df, 0.0, "greater"),
        "beyond_margin": one_sided_p(est, se, df, margin, "greater"),
        "below_margin": one_sided_p(est, se, df, margin, "less"),
        "above_minus_margin": one_sided_p(est, se, df, -margin, "greater"),
        "worse": one_sided_p(est, se, df, 0.0, "less"),
    }
    return res


def stratum_deltas(x, alpha: float = ALPHA) -> dict:
    """Per-stratum Delta_s with its own one-sample t interval (k_s - 1 df): descriptive (10.3)."""
    return {s: linear_combination({s: v}, {s: 1.0}, alpha) for s, v in _as_strata(x).items()}


# ---------------------------------------------------------------------------
# Decision partition (10.2)
# ---------------------------------------------------------------------------
def decide(ci, margin: float = MARGIN, p_no_advantage_at_0: float | None = None,
           false_superior_rate: float | None = None) -> dict:
    """The ordered decision partition of protocol 10.2 (margin m = 0.5).

    1. **Superior** if the lower bound > 0; sub-labels "below the margin" (upper bound < m), "beyond the
       margin" (lower bound > m) and "size-sensitive (skew)" (projected false-Superior rate > 0.035).
    2. Otherwise **no meaningful advantage** if the upper bound < m; sub-labels "equivalent" (lower bound
       > -m) and "worse" (upper bound < 0), which can apply together.
    3. Otherwise **inconclusive**, labeled "inconclusive (low-powered)" when the projected
       P(no meaningful advantage | Delta = 0) < 0.8.

    ``p_no_advantage_at_0`` is printed beside the verdict (``label_with_power``).
    """
    lo, hi = float(ci[0]), float(ci[1])
    subs = []
    if math.isnan(lo) or math.isnan(hi):
        verdict = "not computable"
    elif lo > 0:
        verdict = "Superior"
        if hi < margin:
            subs.append("below the margin")
        if lo > margin:
            subs.append("beyond the margin")
        if false_superior_rate is not None and false_superior_rate > SKEW_RATE_THRESHOLD:
            subs.append("size-sensitive (skew)")
    elif hi < margin:
        verdict = "no meaningful advantage"
        if lo > -margin:
            subs.append("equivalent")
        if hi < 0:
            subs.append("worse")
    else:
        verdict = "inconclusive"
        if p_no_advantage_at_0 is not None and p_no_advantage_at_0 < LOW_POWER_THRESHOLD:
            subs.append("low-powered")
    label = verdict + (f" ({'; '.join(subs)})" if subs else "")
    power = ("" if p_no_advantage_at_0 is None else
             f" [projected P(no meaningful advantage | Delta = 0) = {p_no_advantage_at_0:.3f}]")
    return dict(verdict=verdict, sublabels=subs, label=label, label_with_power=label + power, margin=margin,
                ci=[lo, hi], p_no_meaningful_advantage_at_0=p_no_advantage_at_0,
                false_superior_rate=false_superior_rate)


# ---------------------------------------------------------------------------
# Holm (10.3 Family 1, 10.4 Family 2)
# ---------------------------------------------------------------------------
def holm(items: Sequence[Mapping], alpha: float = ALPHA) -> dict:
    """Holm's step-down procedure on two-sided p-values with directional conclusions.

    ``items``: ``[{"name", "estimate", "p"}]``. Members without a finite p-value are not tested (they
    stay in the output with ``skipped``), so the family shrinks. Sorted by p (ties keep input order),
    H_(i) is rejected while p_(i) <= alpha / (k - i + 1); the first non-rejection stops the procedure.
    A rejected contrast concludes in the direction of its estimate ("A* higher" for a positive
    contrast, "A* lower" for a negative one). Adjusted p-values: max_{j <= i} min(1, (k - j + 1) p_(j)).
    """
    rows = [dict(r) for r in items]
    valid = [i for i, r in enumerate(rows) if r.get("p") is not None and math.isfinite(float(r["p"]))]
    for i, r in enumerate(rows):
        if i not in valid:
            r.update(holm_rank=None, holm_threshold=None, p_adjusted=None, rejected=False, direction=None,
                     conclusion="not tested (no p-value)", skipped=True)
    k = len(valid)
    order = sorted(valid, key=lambda i: (float(rows[i]["p"]), i))
    stop = False
    running = 0.0
    for rank, i in enumerate(order, start=1):
        r = rows[i]
        p = float(r["p"])
        thr = alpha / (k - rank + 1)
        running = max(running, min(1.0, (k - rank + 1) * p))
        rej = (not stop) and p <= thr
        if not rej:
            stop = True
        est = float(r.get("estimate", float("nan")))
        r.update(holm_rank=rank, holm_threshold=thr, p_adjusted=running, rejected=bool(rej),
                 direction=("A* higher" if est > 0 else "A* lower" if est < 0 else "none") if rej else None,
                 conclusion=(f"{'A* higher' if est > 0 else 'A* lower'} than {r.get('name')}" if rej and est != 0
                             else "no conclusion"))
    return dict(alpha=alpha, family_size=k, method="Holm step-down, two-sided, directional conclusions",
                contrasts=rows)


# ---------------------------------------------------------------------------
# Cluster values (4.2, 10.1)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Opponent:
    """A held-out opponent: ``stratum`` (H_R, A_R, L_R), ``cluster`` (cell, author or family) and
    ``variant`` (A/B/K for H_R; the strategy index or instance otherwise)."""

    name: str
    stratum: str
    cluster: str
    variant: str = ""


def _clusters(opponents) -> dict:
    out = {}
    for o in opponents:
        if o.stratum not in STRATA:
            raise ValueError(f"opponent {o.name!r}: unknown stratum {o.stratum!r}")
        out.setdefault(o.stratum, {}).setdefault(str(o.cluster), []).append(o)
    return out


def within_cluster_weights(members: Sequence[Opponent], stratum: str) -> dict:
    """Weights of a cluster's members in the cluster value (4.2): H_R cells 1/2 x mean(A, B) + 1/2 x K
    (mean(A, B) without K; K alone without A/B); authors and families: equal weights."""
    members = list(members)
    if not members:
        return {}
    if stratum != H_R:
        return {o.name: 1.0 / len(members) for o in members}
    bad = [o.name for o in members if o.variant not in H_VARIANTS_AB + (H_VARIANT_K,)]
    if bad:
        raise ValueError(f"H_R members need variant A, B or K: {bad}")
    ab = [o for o in members if o.variant in H_VARIANTS_AB]
    kk = [o for o in members if o.variant == H_VARIANT_K]
    if ab and kk:
        w = {o.name: 0.5 / len(ab) for o in ab}
        w.update({o.name: 0.5 / len(kk) for o in kk})
        return w
    grp = ab or kk
    return {o.name: 1.0 / len(grp) for o in grp}


def cluster_values(u: Mapping, opponents: Sequence[Opponent], h_variants: Sequence[str] | None = None,
                   strata: Sequence[str] | None = None) -> dict:
    """``{stratum: {cluster: value}}`` from per-opponent values ``u[name]`` (4.2).

    ``h_variants`` restricts H_R to those variants (cells without them are omitted), e.g. ``("K",)``
    for the K part of Delta_clean or ``("A",)`` for the per-variant Delta; ``strata`` restricts the
    strata returned."""
    out = {}
    for s, cl in _clusters(opponents).items():
        if strata is not None and s not in strata:
            continue
        for c, mem in cl.items():
            if s == H_R and h_variants is not None:
                mem = [o for o in mem if o.variant in h_variants]
                if not mem:
                    continue
            w = within_cluster_weights(mem, s)
            out.setdefault(s, {})[c] = float(sum(wt * float(u[nm]) for nm, wt in w.items()))
    return out


def opponent_weights(opponents: Sequence[Opponent], weights: Mapping | None = None) -> dict:
    """omega_r such that U(d; R) = sum_r omega_r U(d; r): w_s / k_s times the within-cluster weight
    (protocol 1, 4.2). Stratum weights are renormalized over the strata that have clusters."""
    cl = _clusters(opponents)
    w = dict(STRATUM_WEIGHTS if weights is None else weights)
    present = {s: float(v) for s, v in w.items() if s in cl}
    tot = sum(present.values())
    out = {}
    for s, ws in present.items():
        k = len(cl[s])
        for mem in cl[s].values():
            for nm, wt in within_cluster_weights(mem, s).items():
                out[nm] = out.get(nm, 0.0) + (ws / tot) / k * wt
    return out


def pool_value(u: Mapping, opponents: Sequence[Opponent], weights: Mapping | None = None) -> float:
    """U(d; R) = sum_s w_s (1 / k_s) sum_clusters (cluster value) (protocol 1)."""
    return float(sum(om * float(u[nm]) for nm, om in opponent_weights(opponents, weights).items()))


def cluster_differences(cv1: Mapping, cv2: Mapping) -> dict:
    """Paired cluster differences ``{stratum: array}`` (clusters in sorted order) of two delegates'
    cluster values; both must have the same clusters."""
    out = {}
    for s in cv1:
        if s not in cv2:
            raise ValueError(f"stratum {s!r} missing from the second delegate")
        c1, c2 = cv1[s], cv2[s]
        if set(c1) != set(c2):
            raise ValueError(f"stratum {s!r}: the two delegates have different clusters")
        out[s] = np.array([c1[c] - c2[c] for c in sorted(c1)], dtype=np.float64)
    extra = set(cv2) - set(cv1)
    if extra:
        raise ValueError(f"strata {sorted(extra)} missing from the first delegate")
    return out


# ---------------------------------------------------------------------------
# Secondary and robustness analyses (10.3)
# ---------------------------------------------------------------------------
def delta_clean(k_diffs: Sequence[float], l_diffs: Sequence[float], alpha: float = ALPHA,
                margin: float = MARGIN) -> dict:
    """Delta_clean on K U L_R with weights 1/2 each (10.3): the K part is the K-variant difference of
    each H_R cell that has K (clusters = cells), the L part the L_R family differences. Same interval
    method; a missing part is dropped and the weight renormalized (the output says so)."""
    res = stratified_contrast({"K": list(k_diffs), L_R: list(l_diffs)}, weights={"K": 0.5, L_R: 0.5},
                              alpha=alpha, margin=margin)
    res["definition"] = "Delta_clean = 1/2 x mean over H_R cells of the K-variant difference + 1/2 x Delta_L"
    return res


def carried_by(x, verdict: str, weights: Mapping | None = None, alpha: float = ALPHA) -> dict:
    """The "carried by stratum s" check of 10.3, applied only after a Superior verdict.

    Condition 1: Delta_s minus the mean Delta of the other strata has a 95% lower bound above 0.
    Condition 2: Delta recomputed without s (the other strata weighted equally, 1/2 each) has a lower
    bound at or below 0. Both: the flag "model-specific exploitation" (H_R), "home advantage" (A_R) or
    "carried by L_R" (L_R). Condition 2 alone: "not established without s" (no mechanism named).
    """
    if verdict != "Superior":
        return dict(checked=False, reason=f"checked only after a Superior verdict (verdict: {verdict})",
                    flags=[])
    xs = _as_strata(x)
    w = dict(STRATUM_WEIGHTS if weights is None else weights)
    present = [s for s in w if s in xs]
    out, flags = {}, []
    for s in present:
        others = [o for o in present if o != s]
        if not others:
            continue
        c1 = linear_combination(xs, {s: 1.0, **{o: -1.0 / len(others) for o in others}}, alpha)
        c2 = linear_combination(xs, {o: 1.0 / len(others) for o in others}, alpha)
        lb1, lb2 = c1["ci"][0], c2["ci"][0]
        cond1 = None if math.isnan(lb1) else bool(lb1 > 0)
        cond2 = None if math.isnan(lb2) else bool(lb2 <= 0)
        if cond1 and cond2:
            flag = CARRIED_FLAG_NAMES[s]
        elif cond2:
            flag = not_established(s)
        else:
            flag = None
        if flag:
            flags.append(flag)
        out[s] = dict(condition1=cond1, condition2=cond2, flag=flag,
                      stratum_minus_others=c1, without_stratum=c2)
    return dict(checked=True, strata=out, flags=flags)


def robust_positive(verdict: str, stratum_estimates: Mapping) -> bool:
    """10.3: a Superior verdict with positive point estimates in all three strata."""
    vals = [stratum_estimates.get(s) for s in STRATA]
    return bool(verdict == "Superior" and all(v is not None and v > 0 for v in vals))


def leave_one_cluster_out(x_by_cluster: Mapping, stratum: str = A_R, weights: Mapping | None = None,
                          alpha: float = ALPHA) -> dict:
    """Delta with each cluster of ``stratum`` left out in turn (10.3: leave-one-author-out for A_R).

    ``x_by_cluster``: ``{stratum: {cluster: difference}}``."""
    rows = []
    cl = x_by_cluster.get(stratum, {})
    for c in sorted(cl):
        x = {s: ({k: v for k, v in d.items() if k != c} if s == stratum else d) for s, d in x_by_cluster.items()}
        r = stratified_contrast(x, weights, alpha)
        rows.append(dict(left_out=c, estimate=r["estimate"], ci=r["ci"], df=r["df"], note=r["note"]))
    ests = [r["estimate"] for r in rows]
    return dict(stratum=stratum, rows=rows, min=min(ests) if ests else None, max=max(ests) if ests else None)


def method_level(a_star: Mapping, winners: Sequence[Mapping], weights: Mapping | None = None,
                 alpha: float = ALPHA) -> dict:
    """The method-level interval of 10.3 against the control winners of the K seeds (K = 5 planned).

    ``a_star`` and each element of ``winners``: cluster values ``{stratum: {cluster: value}}``.
    Delta_k = Delta(A*, winner of seed k). Centre: mean_k Delta_k. Variance: the opponent-level
    variance of the per-cluster contrast (A* minus the seed-averaged winners), i.e. the stratified
    variance sum_s w_s^2 s_s^2 / k_s, plus the between-seed variance of Delta_k divided by K.
    Satterthwaite df, with the seed term on K - 1 (= 4) df. Also the median and range of Delta_k.
    The AI arm's run-to-run variance cannot be estimated (one AI discovery run)."""
    K = len(winners)
    if K < 1:
        raise ValueError("no control winners")
    deltas = [stratified_contrast(cluster_differences(a_star, w), weights, alpha)["estimate"] for w in winners]
    avg = {s: {c: float(np.mean([w[s][c] for w in winners])) for c in a_star[s]} for s in a_star}
    opp = stratified_contrast(cluster_differences(a_star, avg), weights, alpha)
    centre = float(np.mean(deltas))
    v_opp = opp["se"] ** 2
    v_seed = float(np.var(deltas, ddof=1)) / K if K >= 2 else float("nan")
    V = v_opp + v_seed
    note = None
    if K < 2 or math.isnan(V):
        se = df = lo = hi = float("nan")
        note = "fewer than 2 control seeds or an inestimable stratum variance: no method-level interval"
    else:
        se = math.sqrt(V)
        den = sum(t["var_term"] ** 2 / (t["k"] - 1) for t in opp["strata"].values())
        den += v_seed ** 2 / (K - 1)
        df = float("inf") if den == 0 else V * V / den
        q = float(t_ppf(1 - alpha / 2, df))
        lo, hi = centre - q * se, centre + q * se
    return dict(centre=centre, deltas=deltas, median=float(np.median(deltas)), min=float(min(deltas)),
                max=float(max(deltas)), range=float(max(deltas) - min(deltas)), n_seeds=K, se=se, df=df,
                ci=[lo, hi], var_opponent=v_opp, var_seed=v_seed, seed_df=K - 1, opponent_level=opp,
                note=note, statement="The AI arm's run-to-run variance cannot be estimated (one AI discovery "
                                     "run); this interval covers opponent and control-seed variation only.")


def cluster_bootstrap(x, weights: Mapping | None = None, B: int = BOOTSTRAP_REPLICATES, seed: int = 0,
                      alpha: float = ALPHA) -> dict:
    """One-stage cluster bootstrap within strata (10.1): each replicate resamples k_s clusters with
    replacement in every stratum (strata in the order H_R, A_R, L_R, then any others sorted) and
    recomputes Delta with the fixed stratum weights; percentile interval (numpy's default 'linear'
    quantiles). Descriptive sensitivity analysis, not a test."""
    xs = _as_strata(x)
    w = dict(STRATUM_WEIGHTS if weights is None else weights)
    present = {s: float(v) for s, v in w.items() if s in xs}
    tot = sum(present.values())
    rng = np.random.default_rng(int(seed))
    est = np.zeros(int(B))
    for s in _ordered(present):
        v = xs[s]
        idx = rng.integers(0, v.size, size=(int(B), v.size))
        est += (present[s] / tot) * v[idx].mean(axis=1)
    lo, hi = np.quantile(est, [alpha / 2, 1 - alpha / 2])
    return dict(ci=[float(lo), float(hi)], replicates=int(B), seed=int(seed), mean=float(est.mean()),
                sd=float(est.std(ddof=1)) if B > 1 else float("nan"), method="percentile",
                weights={s: present[s] / tot for s in present})


def dirichlet_reweighting(x, weights: Mapping | None = None, draws: int = DIRICHLET_DRAWS, seed: int = 0) -> dict:
    """Dirichlet(1) reweighting of the clusters within each stratum, keeping the stratum weights
    (10.3): P(Delta > 0), i.e. P(A* ranks above C*), over ``draws`` draws (descriptive, not a
    posterior probability)."""
    xs = _as_strata(x)
    w = dict(STRATUM_WEIGHTS if weights is None else weights)
    present = {s: float(v) for s, v in w.items() if s in xs}
    tot = sum(present.values())
    rng = np.random.default_rng(int(seed))
    est = np.zeros(int(draws))
    for s in _ordered(present):
        v = xs[s]
        g = rng.dirichlet(np.ones(v.size), size=int(draws))
        est += (present[s] / tot) * (g @ v)
    return dict(p_above=float(np.mean(est > 0)), draws=int(draws), seed=int(seed), mean=float(est.mean()),
                weights={s: present[s] / tot for s in present})


def _ordered(keys) -> list:
    keys = list(keys)
    return [s for s in STRATA if s in keys] + sorted(k for k in keys if k not in STRATA)


# ---------------------------------------------------------------------------
# Power projection and skew check (10.2)
# ---------------------------------------------------------------------------
def projection_scales(cluster_sizes: Mapping, correlations: Mapping | None = None) -> dict:
    """Per-cluster SD multipliers c_j = sqrt(rho_s + (1 - rho_s) / m_j) of the projection: a cluster
    of m_j members with intra-cluster correlation rho_s and member SD sd has a cluster-mean SD of
    c_j x sd. H_R cells have rho = 1 (the H_F cell means stand in for them directly)."""
    rho = dict(PROJECTION_CORRELATIONS if correlations is None else correlations)
    out = {}
    for s, sizes in cluster_sizes.items():
        m = np.asarray(sizes, dtype=np.float64)
        if m.size and np.any(m < 1):
            raise ValueError(f"cluster sizes of {s} must be >= 1")
        r = float(rho[s])
        out[s] = np.sqrt(r + (1.0 - r) / m) if m.size else m
    return out


def _bounds(X: Mapping, weights: Mapping, alpha: float):
    """Vectorized stratified t bounds: X[s] is (runs, k_s); returns (lo, hi) arrays."""
    present = {s: float(v) for s, v in weights.items() if s in X}
    tot = sum(present.values())
    est = 0.0
    V = 0.0
    den = 0.0
    for s in _ordered(present):
        a = X[s]
        k = a.shape[1]
        ws = present[s] / tot
        term = ws * ws * a.var(axis=1, ddof=1) / k
        est = est + ws * a.mean(axis=1)
        V = V + term
        den = den + term * term / (k - 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        df = np.where(den > 0, V * V / np.where(den > 0, den, 1.0), np.inf)
    q = t_ppf(1 - alpha / 2, df)
    se = np.sqrt(V)
    return est - q * se, est + q * se


def _rates(lo, hi, margin: float) -> dict:
    sup = lo > 0
    noadv = ~sup & (hi < margin)
    return dict(superior=float(sup.mean()), no_meaningful_advantage=float(noadv.mean()),
                equivalent=float((noadv & (lo > -margin)).mean()), worse=float((noadv & (hi < 0)).mean()),
                inconclusive=float((~sup & ~noadv).mean()))


def power_projection(plugin_sd: Mapping, cluster_sizes: Mapping, *, seed: int, runs: int = POWER_RUNS,
                     margin: float = MARGIN, alpha: float = ALPHA, weights: Mapping | None = None,
                     correlations: Mapping | None = None) -> dict:
    """The power projection of 10.2 (Gaussian; 20,000 runs).

    ``plugin_sd``: per-stratum SD of A* - C* on F: for H_R the SD of the H_F cell-mean differences, for
    A_R and L_R the SD over L_F opponents (L_F stands in for both). ``cluster_sizes``: the realized
    members per cluster in each stratum (H_R: one value per cell; A_R: strategies per author, 4
    planned; L_R: instances per family, 2 planned). A cluster value is Delta + sd_s x c_j x Z with
    c_j from :func:`projection_scales` (intra-author correlation 0.3, within-family 0.5). Each run
    applies the decision partition with the primary interval. The same noise is used for Delta = 0
    and Delta = m (common random numbers). Returns P(no meaningful advantage | Delta = 0) and
    P(Superior | Delta = m), plus every outcome rate at both values."""
    rng = np.random.default_rng(int(seed))
    scales = projection_scales(cluster_sizes, correlations)
    w = dict(STRATUM_WEIGHTS if weights is None else weights)
    noise = {}
    for s in _ordered([s for s in w if s in scales and scales[s].size]):
        Z = rng.standard_normal((int(runs), scales[s].size))
        noise[s] = float(plugin_sd[s]) * scales[s][None, :] * Z
    out = {}
    for key, delta in (("at_delta_0", 0.0), ("at_delta_m", float(margin))):
        lo, hi = _bounds({s: delta + v for s, v in noise.items()}, w, alpha)
        out[key] = _rates(lo, hi, margin)
    return dict(runs=int(runs), seed=int(seed), margin=float(margin),
                plugin_sd={s: float(plugin_sd[s]) for s in noise},
                cluster_sizes={s: [int(v) for v in cluster_sizes[s]] for s in noise},
                correlations={s: float((PROJECTION_CORRELATIONS if correlations is None else correlations)[s])
                              for s in noise},
                p_no_meaningful_advantage_at_0=out["at_delta_0"]["no_meaningful_advantage"],
                p_superior_at_m=out["at_delta_m"]["superior"],
                p_superior_at_0=out["at_delta_0"]["superior"],
                p_no_meaningful_advantage_at_m=out["at_delta_m"]["no_meaningful_advantage"],
                p_equivalent_at_0=out["at_delta_0"]["equivalent"], **out)


def skewness(values) -> float | None:
    """Sample skewness (adjusted Fisher-Pearson G1, ``scipy.stats.skew(bias=False)``); None below 3 values
    or for constant values."""
    v = np.asarray(values, dtype=np.float64).ravel()
    if v.size < 3 or float(v.std()) == 0.0:
        return None
    return float(_st.skew(v, bias=False))


def skew_projection(centered: Mapping, cluster_sizes: Mapping, *, seed: int, runs: int = POWER_RUNS,
                    margin: float = MARGIN, alpha: float = ALPHA, weights: Mapping | None = None,
                    correlations: Mapping | None = None) -> dict:
    """The skew check of 10.2: the false-Superior rate of the projection when the cluster effects are
    resampled (with replacement) from the CENTERED A* - C* differences on F instead of drawn from a
    normal. ``centered[s]``: the stand-in differences of stratum s (H_R: H_F cell means; A_R and L_R:
    L_F opponents); they are re-centered here. A cluster value is c_j x e* (Delta = 0), with c_j from
    :func:`projection_scales`, so the cluster-level variance matches the Gaussian projection (the
    skew of e* is kept in full, i.e. not reduced by within-cluster averaging: conservative). A rate
    above 0.035 gives a Superior verdict the sub-label "size-sensitive (skew)"."""
    rng = np.random.default_rng(int(seed))
    scales = projection_scales(cluster_sizes, correlations)
    w = dict(STRATUM_WEIGHTS if weights is None else weights)
    X, sk = {}, {}
    for s in _ordered([s for s in w if s in scales and scales[s].size]):
        e = np.asarray(centered[s], dtype=np.float64).ravel()
        if e.size < 2:
            raise ValueError(f"stratum {s}: need at least 2 stand-in differences")
        e = e - e.mean()
        idx = rng.integers(0, e.size, size=(int(runs), scales[s].size))
        X[s] = scales[s][None, :] * e[idx]
        sk[s] = skewness(e)
    lo, hi = _bounds(X, w, alpha)
    rate = float(np.mean(lo > 0))
    return dict(false_superior_rate=rate, threshold=SKEW_RATE_THRESHOLD, size_sensitive=bool(rate > SKEW_RATE_THRESHOLD),
                runs=int(runs), seed=int(seed), skewness_of_standins=sk, rates_at_delta_0=_rates(lo, hi, margin))


# ---------------------------------------------------------------------------
# Simulation error (10.1 footnotes) and S3 (protocol 2)
# ---------------------------------------------------------------------------
def simulation_se(omega: Mapping, cov: Mapping, contrast, n) -> float:
    """Simulation SE of a stratified contrast from the per-match series (10.1).

    ``omega[r]``: opponent r's weight in the contrast (:func:`opponent_weights`); ``cov[r]``: the
    covariance matrix (ddof 1) over matches of the members' role-averaged per-match payoffs against r;
    ``contrast``: the member coefficients (e.g. +1 for A*, -1 for C*); ``n``: matches per opponent (an
    int or ``{r: n_r}``). Opponents have independent seeds, so Var = sum_r omega_r^2 a' C_r a / n_r."""
    a = np.asarray(contrast, dtype=np.float64)
    tot = 0.0
    for r, om in omega.items():
        C = np.asarray(cov[r], dtype=np.float64)
        nr = n[r] if isinstance(n, Mapping) else n
        tot += float(om) ** 2 * float(a @ C @ a) / float(nr)
    return math.sqrt(max(tot, 0.0))


def s3_ratio(value_s3: float, value_e0: float, band: float = S3_BAND) -> dict:
    """S3 reporting (protocol 2): the ratio of the S3 value to 2 x the E0 value, within the +-2% band
    when |ratio - 1| <= 0.02 (exact doubling does not hold on discrete grids)."""
    den = 2.0 * float(value_e0)
    if den == 0.0 or not math.isfinite(den) or not math.isfinite(float(value_s3)):
        return dict(ratio=None, within_band=None, band=band, value_s3=value_s3, value_e0=value_e0)
    r = float(value_s3) / den
    return dict(ratio=r, within_band=bool(abs(r - 1.0) <= band), band=band, value_s3=float(value_s3),
                value_e0=float(value_e0))
