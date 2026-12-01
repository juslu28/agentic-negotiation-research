"""Tests of negotiation.analysis (protocol section 10): hand-computed intervals, df, p-values,
the decision partition, Holm, cluster values, the method level, Delta_clean, the carried-by
check, bootstrap / Dirichlet determinism and the power projection."""
import math

import numpy as np
import pytest
from scipy import stats

from negotiation import analysis as A

H, AR, L = A.H_R, A.A_R, A.L_R


# ---------------------------------------------------------------------------
# t distribution and p-values
# ---------------------------------------------------------------------------
def test_t_quantiles_known_values():
    assert A.t_ppf(0.975, 10) == pytest.approx(2.228139, abs=1e-6)
    assert A.t_ppf(0.975, 4) == pytest.approx(2.776445, abs=1e-6)
    assert A.t_ppf(0.975, math.inf) == pytest.approx(1.959964, abs=1e-6)
    assert A.t_cdf(2.228139, 10) == pytest.approx(0.975, abs=1e-6)


def test_one_stratum_is_the_one_sample_t():
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    r = A.linear_combination({H: x}, {H: 1.0})
    ref = stats.ttest_1samp(x, 0.0)
    ci = ref.confidence_interval(0.95)
    assert r["estimate"] == pytest.approx(3.0)
    assert r["se"] == pytest.approx(math.sqrt(2.5 / 5))
    assert r["df"] == pytest.approx(4.0)
    assert r["ci"][0] == pytest.approx(ci.low) and r["ci"][1] == pytest.approx(ci.high)
    assert r["ci"][0] == pytest.approx(3.0 - 2.776445 * math.sqrt(0.5), abs=1e-5)
    assert r["p_two_sided"] == pytest.approx(ref.pvalue)
    # the stratified contrast with only one stratum present is the same t (weights renormalized)
    s = A.stratified_contrast({H: x})
    assert s["ci"] == pytest.approx(r["ci"]) and s["df"] == pytest.approx(4.0)
    assert s["missing_strata"] == [AR, L] and "renormalized" in s["note"]


def test_stratified_interval_and_satterthwaite_df_by_hand():
    x = {H: [1.0, 3.0], AR: [0.0, 0.0, 3.0], L: [2.0, 2.0, 2.0, 6.0]}
    r = A.stratified_contrast(x)
    # Delta = (2 + 1 + 3) / 3; each w^2 s^2 / k term is 1/9 (s^2 = 2, 3, 4; k = 2, 3, 4)
    assert r["estimate"] == pytest.approx(2.0)
    assert r["se"] ** 2 == pytest.approx(1.0 / 3.0)
    assert r["df"] == pytest.approx(54.0 / 11.0)          # (1/3)^2 / ((1/81)(1/1 + 1/2 + 1/3))
    q = stats.t.ppf(0.975, 54.0 / 11.0)
    assert r["ci"][0] == pytest.approx(2.0 - q * math.sqrt(1 / 3))
    assert r["ci"][1] == pytest.approx(2.0 + q * math.sqrt(1 / 3))
    t = 2.0 / math.sqrt(1 / 3)
    assert r["p_two_sided"] == pytest.approx(2 * stats.t.sf(t, 54 / 11))
    p = r["p_one_sided"]
    assert p["superior"] == pytest.approx(stats.t.sf(t, 54 / 11))
    assert p["worse"] == pytest.approx(stats.t.cdf(t, 54 / 11))
    assert p["below_margin"] == pytest.approx(stats.t.cdf((2.0 - 0.5) / math.sqrt(1 / 3), 54 / 11))
    assert p["above_minus_margin"] == pytest.approx(stats.t.sf((2.0 + 0.5) / math.sqrt(1 / 3), 54 / 11))
    assert p["beyond_margin"] == pytest.approx(stats.t.sf((2.0 - 0.5) / math.sqrt(1 / 3), 54 / 11))
    # each one-sided test at 2.5% matches one bound of the 95% interval
    assert (p["superior"] < 0.025) == (r["ci"][0] > 0)


def test_linear_combination_coefficients_by_hand():
    x = {H: [1.0, 3.0], AR: [0.0, 0.0, 3.0], L: [2.0, 2.0, 2.0, 6.0]}
    r = A.linear_combination(x, {H: 1.0, AR: -0.5, L: -0.5})
    assert r["estimate"] == pytest.approx(2.0 - 0.5 * (1.0 + 3.0))
    V = 2 / 2 + 0.25 * 3 / 3 + 0.25 * 4 / 4                    # c^2 s^2 / k
    den = (2 / 2) ** 2 / 1 + (0.25) ** 2 / 2 + (0.25) ** 2 / 3
    assert r["se"] ** 2 == pytest.approx(V) and r["df"] == pytest.approx(V * V / den)
    # a zero coefficient ignores (and does not require) the stratum
    r2 = A.linear_combination({AR: [0.0, 0.0, 3.0], L: [2.0, 2.0, 2.0, 6.0]}, {H: 0.0, AR: 0.5, L: 0.5})
    assert r2["estimate"] == pytest.approx(2.0)


def test_degenerate_cases():
    one = A.stratified_contrast({H: [1.0], AR: [1.0, 2.0], L: [0.0, 1.0]})
    assert math.isnan(one["se"]) and math.isnan(one["ci"][0]) and "fewer than 2" in one["note"]
    assert A.decide(one["ci"])["verdict"] == "not computable"
    zero = A.stratified_contrast({H: [0.3, 0.3], AR: [0.3, 0.3], L: [0.3, 0.3]})
    assert zero["se"] == 0 and math.isinf(zero["df"]) and zero["ci"] == pytest.approx([0.3, 0.3])
    assert zero["p_two_sided"] == 0.0 and zero["p_one_sided"]["superior"] == 0.0
    with pytest.raises(ValueError):
        A.linear_combination({H: [1.0, 2.0]}, {AR: 1.0})


# ---------------------------------------------------------------------------
# Decision partition (10.2): every branch
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("ci,kw,label", [
    ((0.1, 0.4), {}, "Superior (below the margin)"),
    ((0.6, 1.0), {}, "Superior (beyond the margin)"),
    ((0.2, 0.9), {}, "Superior"),
    ((0.2, 0.9), {"false_superior_rate": 0.04}, "Superior (size-sensitive (skew))"),
    ((0.2, 0.9), {"false_superior_rate": 0.035}, "Superior"),
    ((0.6, 1.0), {"false_superior_rate": 0.05}, "Superior (beyond the margin; size-sensitive (skew))"),
    ((-0.4, 0.3), {}, "no meaningful advantage (equivalent)"),
    ((-0.9, -0.1), {}, "no meaningful advantage (worse)"),
    ((-0.4, -0.1), {}, "no meaningful advantage (equivalent; worse)"),
    ((-0.9, 0.3), {}, "no meaningful advantage"),
    ((-0.1, 0.6), {}, "inconclusive"),
    ((-0.1, 0.6), {"p_no_advantage_at_0": 0.79}, "inconclusive (low-powered)"),
    ((-0.1, 0.6), {"p_no_advantage_at_0": 0.8}, "inconclusive"),
    ((0.0, 0.4), {}, "no meaningful advantage (equivalent)"),   # lower bound exactly 0 is not > 0
    ((-0.5, 0.5), {}, "inconclusive"),                      # upper bound exactly m is not < m
    ((-0.5, 0.2), {}, "no meaningful advantage"),           # lower bound exactly -m is not > -m
])
def test_decision_partition(ci, kw, label):
    d = A.decide(ci, **kw)
    assert d["label"] == label


def test_power_printed_beside_verdict():
    d = A.decide((0.1, 0.9), p_no_advantage_at_0=0.903)
    assert d["label_with_power"].endswith("[projected P(no meaningful advantage | Delta = 0) = 0.903]")


# ---------------------------------------------------------------------------
# Holm (Family 1 and Family 2)
# ---------------------------------------------------------------------------
def _holm(ps, ests=None):
    ests = ests or [1.0] * len(ps)
    items = [{"name": f"c{i}", "estimate": e, "p": p} for i, (p, e) in enumerate(zip(ps, ests))]
    return A.holm(items)["contrasts"]


def test_holm_truth_table():
    rows = _holm([0.01, 0.04, 0.03, 0.005])
    assert [r["rejected"] for r in rows] == [True, False, False, True]
    assert [r["p_adjusted"] for r in rows] == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert [r["holm_threshold"] for r in rows] == pytest.approx([0.05 / 3, 0.05, 0.025, 0.0125])
    assert [r["rejected"] for r in _holm([0.02, 0.02])] == [True, True]
    assert [r["rejected"] for r in _holm([0.2, 0.3, 0.01])] == [False, False, True]
    assert [r["rejected"] for r in _holm([0.013, 0.2, 0.3, 0.4])] == [False, False, False, False]
    assert [r["rejected"] for r in _holm([0.012, 0.2, 0.3, 0.4])] == [True, False, False, False]
    # step-down stops at the first non-rejection even if a later p is below its own threshold
    assert [r["rejected"] for r in _holm([0.001, 0.03, 0.04])] == [True, False, False]


def test_holm_directions_and_shrinking_family():
    rows = _holm([0.001, 0.002, 0.5], ests=[0.7, -0.4, 0.1])
    assert [r["direction"] for r in rows] == ["A* higher", "A* lower", None]
    assert rows[1]["conclusion"] == "A* lower than c1"
    res = A.holm([{"name": "H1", "estimate": 1.0, "p": 0.03}, {"name": "H2", "p": None},
                  {"name": "H3", "estimate": 1.0, "p": 0.02}])
    assert res["family_size"] == 2
    assert [r["rejected"] for r in res["contrasts"]] == [True, False, True]
    assert res["contrasts"][1]["skipped"] and res["contrasts"][1]["conclusion"] == "not tested (no p-value)"


# ---------------------------------------------------------------------------
# Cluster values (4.2)
# ---------------------------------------------------------------------------
def _design():
    O = A.Opponent
    return [O("hA1", H, "c1", "A"), O("hB1", H, "c1", "B"), O("hK1", H, "c1", "K"),
            O("hA2", H, "c2", "A"), O("hB2", H, "c2", "B"),                       # K dropped in c2
            O("a1s1", AR, "a1", "1"), O("a1s2", AR, "a1", "2"), O("a2s1", AR, "a2", "1"),
            O("l1i1", L, "f1", "1"), O("l1i2", L, "f1", "2"), O("l2i1", L, "f2", "1")]


def test_cluster_values_rules():
    u = {"hA1": 1.0, "hB1": 3.0, "hK1": 10.0, "hA2": 2.0, "hB2": 4.0, "a1s1": 1.0, "a1s2": 2.0,
         "a2s1": 5.0, "l1i1": 0.0, "l1i2": 1.0, "l2i1": 7.0}
    cv = A.cluster_values(u, _design())
    assert cv[H] == {"c1": pytest.approx(0.5 * 2.0 + 0.5 * 10.0), "c2": pytest.approx(3.0)}
    assert cv[AR] == {"a1": pytest.approx(1.5), "a2": pytest.approx(5.0)}
    assert cv[L] == {"f1": pytest.approx(0.5), "f2": pytest.approx(7.0)}
    assert A.cluster_values(u, _design(), h_variants=("K",))[H] == {"c1": 10.0}
    assert A.cluster_values(u, _design(), h_variants=("A",))[H] == {"c1": 1.0, "c2": 2.0}
    om = A.opponent_weights(_design())
    assert sum(om.values()) == pytest.approx(1.0)
    assert om["hK1"] == pytest.approx(1 / 3 * 1 / 2 * 1 / 2) and om["hA2"] == pytest.approx(1 / 3 * 1 / 2 * 1 / 2)
    expect = (np.mean([6.0, 3.0]) + np.mean([1.5, 5.0]) + np.mean([0.5, 7.0])) / 3
    assert A.pool_value(u, _design()) == pytest.approx(expect)
    # only K in a cell: the cell takes K's value
    only_k = [A.Opponent("k", H, "c", "K")]
    assert A.cluster_values({"k": 4.0}, only_k)[H] == {"c": 4.0}


def test_cluster_differences_requires_matching_clusters():
    with pytest.raises(ValueError):
        A.cluster_differences({H: {"a": 1.0}}, {H: {"b": 1.0}})
    d = A.cluster_differences({H: {"b": 2.0, "a": 1.0}}, {H: {"a": 0.5, "b": 0.5}})
    assert d[H].tolist() == [0.5, 1.5]


# ---------------------------------------------------------------------------
# Method level, Delta_clean, carried-by, LOAO
# ---------------------------------------------------------------------------
def _cv(h, a, l):
    return {H: {f"h{i}": v for i, v in enumerate(h)}, AR: {f"a{i}": v for i, v in enumerate(a)},
            L: {f"l{i}": v for i, v in enumerate(l)}}


def test_method_level_by_hand():
    rng = np.random.default_rng(3)
    a = _cv(rng.normal(5, 1, 4), rng.normal(5, 1, 3), rng.normal(5, 1, 3))
    wins = [_cv(rng.normal(4, 1, 4), rng.normal(4, 1, 3), rng.normal(4, 1, 3)) for _ in range(5)]
    r = A.method_level(a, wins)
    deltas = [A.stratified_contrast(A.cluster_differences(a, w))["estimate"] for w in wins]
    assert r["deltas"] == pytest.approx(deltas)
    assert r["centre"] == pytest.approx(np.mean(deltas))
    assert r["median"] == pytest.approx(np.median(deltas)) and r["range"] == pytest.approx(np.ptp(deltas))
    # opponent-level variance of the per-cluster contrast A* - mean_k W_k
    terms = []
    for s in (H, AR, L):
        x = np.array([a[s][c] - np.mean([w[s][c] for w in wins]) for c in sorted(a[s])])
        terms.append(((1 / 9) * x.var(ddof=1) / x.size, x.size))
    v_opp = sum(t for t, _ in terms)
    v_seed = np.var(deltas, ddof=1) / 5
    assert r["var_opponent"] == pytest.approx(v_opp) and r["var_seed"] == pytest.approx(v_seed)
    V = v_opp + v_seed
    df = V ** 2 / (sum(t ** 2 / (k - 1) for t, k in terms) + v_seed ** 2 / 4)
    assert r["df"] == pytest.approx(df)
    q = stats.t.ppf(0.975, df)
    assert r["ci"] == pytest.approx([r["centre"] - q * math.sqrt(V), r["centre"] + q * math.sqrt(V)])
    assert r["seed_df"] == 4 and "cannot be estimated" in r["statement"]


def test_method_level_seed_term_has_4_df():
    # A* minus the seed-averaged winners is constant within each stratum: only the seed term remains
    a = _cv([1.0, 2.0], [3.0, 4.0], [5.0, 6.0])
    shifts = [0.1, 0.4, -0.2, 0.0, 0.3]
    wins = [_cv([1.0 - s, 2.0 - s], [3.0 - s, 4.0 - s], [5.0 - s, 6.0 - s]) for s in shifts]
    r = A.method_level(a, wins)
    assert r["var_opponent"] == pytest.approx(0.0, abs=1e-24)
    assert r["df"] == pytest.approx(4.0)
    assert r["centre"] == pytest.approx(np.mean(shifts))
    # identical winners: no seed variance, the interval is the primary interval against that winner
    same = A.method_level(a, [_cv([0.0, 1.5], [3.0, 3.5], [4.0, 6.0])] * 5)
    prim = A.stratified_contrast(A.cluster_differences(a, _cv([0.0, 1.5], [3.0, 3.5], [4.0, 6.0])))
    assert same["var_seed"] == 0.0 and same["df"] == pytest.approx(prim["df"])
    assert same["ci"] == pytest.approx(prim["ci"])


def test_delta_clean_weights():
    r = A.delta_clean([1.0, 1.0, 1.0], [3.0, 3.0])
    assert r["estimate"] == pytest.approx(2.0) and r["weights"] == {"K": 0.5, L: 0.5}
    r = A.delta_clean([0.0, 2.0, 1.0], [1.0, 5.0])
    assert r["estimate"] == pytest.approx(0.5 * 1.0 + 0.5 * 3.0)
    assert r["se"] ** 2 == pytest.approx(0.25 * 1.0 / 3 + 0.25 * 8.0 / 2)
    r = A.delta_clean([], [1.0, 5.0])
    assert r["estimate"] == pytest.approx(3.0) and r["weights"] == {L: 1.0} and r["missing_strata"] == ["K"]


def test_carried_by_conditions():
    # H_R carries the result: H strongly positive, A and L near 0
    x = {H: [3.0, 3.2, 2.9, 3.1, 3.05, 2.95], AR: [0.1, -0.2, 0.3, -0.1, 0.0], L: [0.2, -0.3, 0.1, 0.0]}
    prim = A.stratified_contrast(x)
    assert A.decide(prim["ci"])["verdict"] == "Superior"
    r = A.carried_by(x, "Superior")
    assert r["strata"][H]["condition1"] and r["strata"][H]["condition2"]
    assert r["strata"][H]["flag"] == "model-specific exploitation"
    assert "model-specific exploitation" in r["flags"]
    # condition 2 alone: noisy but positive everywhere, dropping any stratum loses significance
    y = {H: [1.0, -0.6, 2.4], AR: [1.2, -0.5, 2.1], L: [0.9, -0.4, 2.2]}
    r2 = A.carried_by(y, "Superior")
    for s in (H, AR, L):
        if r2["strata"][s]["condition2"] and not r2["strata"][s]["condition1"]:
            assert r2["strata"][s]["flag"] == f"not established without {s}"
    assert any(v["flag"] == "not established without A_R" for v in r2["strata"].values())
    # names of the flags
    z = {H: [0.0, 0.1, -0.1, 0.05], AR: [3.0, 3.1, 2.9, 3.05, 2.95], L: [0.0, 0.2, -0.2, 0.1]}
    assert A.carried_by(z, "Superior")["strata"][AR]["flag"] == "home advantage"
    w = {H: [0.0, 0.1, -0.1, 0.05], AR: [0.0, 0.2, -0.2, 0.1], L: [3.0, 3.1, 2.9, 3.05, 2.95]}
    assert A.carried_by(w, "Superior")["strata"][L]["flag"] == "carried by L_R"
    assert A.carried_by(x, "inconclusive")["checked"] is False


def test_carried_by_condition2_uses_half_weights():
    x = {H: [3.0, 3.2, 2.9], AR: [0.1, -0.2, 0.3], L: [0.2, -0.3, 0.1]}
    r = A.carried_by(x, "Superior")["strata"][H]["without_stratum"]
    assert r["coefficients"] == {AR: 0.5, L: 0.5}
    assert r["estimate"] == pytest.approx(0.5 * np.mean([0.1, -0.2, 0.3]) + 0.5 * np.mean([0.2, -0.3, 0.1]))


def test_robust_positive_and_loao():
    assert A.robust_positive("Superior", {H: 0.1, AR: 0.2, L: 0.3})
    assert not A.robust_positive("Superior", {H: 0.1, AR: -0.2, L: 0.3})
    assert not A.robust_positive("inconclusive", {H: 0.1, AR: 0.2, L: 0.3})
    x = {H: {"c1": 1.0, "c2": 2.0}, AR: {"a1": 0.0, "a2": 3.0, "a3": 6.0}, L: {"f1": 1.0, "f2": 1.0}}
    r = A.leave_one_cluster_out(x, AR)
    assert [row["left_out"] for row in r["rows"]] == ["a1", "a2", "a3"]
    assert r["rows"][0]["estimate"] == pytest.approx((1.5 + 4.5 + 1.0) / 3)
    assert r["min"] == pytest.approx((1.5 + 1.5 + 1.0) / 3)


# ---------------------------------------------------------------------------
# Bootstrap, Dirichlet, projections (determinism given the seed; sanity)
# ---------------------------------------------------------------------------
X = {H: [0.3, -0.1, 0.5, 0.2], AR: [1.0, -0.5, 0.4], L: [0.0, 0.6, 0.2]}


def test_bootstrap_determinism_and_degenerate_case():
    np.random.seed(1)
    a = A.cluster_bootstrap(X, B=2000, seed=11)
    np.random.seed(2)
    b = A.cluster_bootstrap(X, B=2000, seed=11)
    c = A.cluster_bootstrap(X, B=2000, seed=12)
    assert a == b and a["ci"] != c["ci"]
    est = A.stratified_contrast(X)["estimate"]
    assert a["ci"][0] < est < a["ci"][1]
    flat = A.cluster_bootstrap({H: [0.2, 0.2], AR: [0.5, 0.5], L: [0.8, 0.8]}, B=500, seed=1)
    assert flat["ci"] == pytest.approx([0.5, 0.5])


def test_dirichlet_determinism():
    np.random.seed(5)
    a = A.dirichlet_reweighting(X, draws=1000, seed=3)
    np.random.seed(6)
    b = A.dirichlet_reweighting(X, draws=1000, seed=3)
    assert a == b and 0.0 < a["p_above"] <= 1.0
    assert A.dirichlet_reweighting({H: [1.0, 2.0], AR: [0.5, 0.1], L: [0.2, 0.3]}, seed=1)["p_above"] == 1.0
    assert A.dirichlet_reweighting({H: [-1.0, -2.0], AR: [-0.5, -0.1], L: [-0.2, -0.3]}, seed=1)["p_above"] == 0.0


def test_power_projection_reproduces_protocol_table():
    sd = {H: 0.30, AR: 1.24, L: 1.24}
    sizes = {H: [1] * 12, AR: [4] * 10, L: [2] * 11}
    r = A.power_projection(sd, sizes, seed=20261130)
    # protocol section 12 at intra-author correlation 0.3: 0.91, 0.90, 0.81
    assert r["p_superior_at_m"] == pytest.approx(0.91, abs=0.015)
    assert r["p_no_meaningful_advantage_at_0"] == pytest.approx(0.90, abs=0.015)
    assert r["p_equivalent_at_0"] == pytest.approx(0.81, abs=0.015)
    assert 0.015 < r["p_superior_at_0"] < 0.035
    eight = A.power_projection(sd, {H: [1] * 12, AR: [4] * 10, L: [2] * 8}, seed=1)
    assert eight["p_superior_at_m"] == pytest.approx(0.83, abs=0.015)
    np.random.seed(9)
    assert A.power_projection(sd, sizes, seed=20261130, runs=500) == A.power_projection(sd, sizes, seed=20261130, runs=500)


def test_power_projection_huge_clusters_near_one():
    r = A.power_projection({H: 0.3, AR: 1.24, L: 1.24}, {H: [1] * 400, AR: [4] * 400, L: [2] * 400},
                           seed=2, runs=4000)
    assert r["p_superior_at_m"] > 0.999
    # at Delta = 0 the inconclusive share vanishes; the false-Superior rate stays near 2.5%
    assert r["at_delta_0"]["inconclusive"] < 0.001
    assert r["p_no_meaningful_advantage_at_0"] == pytest.approx(0.975, abs=0.01)


def test_projection_scales():
    sc = A.projection_scales({H: [1, 1], AR: [4, 3], L: [2]})
    assert sc[H].tolist() == [1.0, 1.0]
    assert sc[AR] == pytest.approx([math.sqrt(0.3 + 0.7 / 4), math.sqrt(0.3 + 0.7 / 3)])
    assert sc[L] == pytest.approx([math.sqrt(0.75)])


def test_skew_projection():
    rng = np.random.default_rng(0)
    sym = {H: rng.normal(0, 0.3, 12), AR: rng.normal(0, 1.2, 22), L: rng.normal(0, 1.2, 22)}
    sizes = {H: [1] * 12, AR: [4] * 10, L: [2] * 8}
    a = A.skew_projection(sym, sizes, seed=4, runs=4000)
    b = A.skew_projection(sym, sizes, seed=4, runs=4000)
    assert a == b and 0.005 < a["false_superior_rate"] < 0.05
    skewed = {H: rng.normal(0, 0.3, 12), AR: np.r_[np.full(20, -0.4), [4.0, 4.0]],
              L: np.r_[np.full(20, -0.4), [4.0, 4.0]]}
    s = A.skew_projection(skewed, sizes, seed=4, runs=4000)
    assert s["skewness_of_standins"][AR] > 2.0
    assert s["false_superior_rate"] != a["false_superior_rate"]
    assert s["size_sensitive"] == (s["false_superior_rate"] > 0.035)


# ---------------------------------------------------------------------------
# Simulation SE and S3
# ---------------------------------------------------------------------------
def test_simulation_se_by_hand():
    omega = {"r1": 0.5, "r2": 0.25, "r3": 0.25}
    cov = {r: np.array([[4.0, 1.0], [1.0, 2.0]]) for r in omega}
    a = [1.0, -1.0]                                  # var of the per-match difference: 4 + 2 - 2 = 4
    se = A.simulation_se(omega, cov, a, 100)
    assert se == pytest.approx(math.sqrt((0.25 + 0.0625 + 0.0625) * 4 / 100))


def test_s3_ratio_band():
    assert A.s3_ratio(10.0, 5.0) == {"ratio": 1.0, "within_band": True, "band": 0.02, "value_s3": 10.0,
                                     "value_e0": 5.0}
    assert A.s3_ratio(10.3, 5.0)["within_band"] is False
    assert A.s3_ratio(10.19, 5.0)["within_band"] is True
    assert A.s3_ratio(1.0, 0.0)["ratio"] is None


def test_skewness_helper():
    assert A.skewness([1.0, 2.0]) is None and A.skewness([1.0, 1.0, 1.0]) is None
    assert A.skewness([1, 2, 3, 10]) == pytest.approx(stats.skew([1, 2, 3, 10], bias=False))
