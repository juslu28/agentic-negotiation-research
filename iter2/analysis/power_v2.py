"""Power and precision projection for protocol v2 (section 9), from iteration 1's variance structure.

Run from the repository root: PYTHONPATH=src python3 <this file> final/stage1_primary.json
Uses negotiation.analysis.power_projection (Delta = 0 and Delta = m) and, for other effect sizes, the same
Gaussian noise (same seed, same draw order) with the same interval code (_bounds, _rates).
"""
import json
import math
import sys

import numpy as np

from negotiation import analysis as an
from negotiation.core import EnvConfig
from negotiation.e2 import E2, expected_pie

SEED = 20261215
RUNS = 20_000
W = {"C": 0.25, "L": 0.25, "A": 0.25, "H": 0.25}

d = json.load(open(sys.argv[1]))
pie_e0 = expected_pie(EnvConfig(T=20, q=0.05, K=1, claims_enabled=False, name="E0"))
pie_e2 = expected_pie(E2)
k_share = 100.0 / pie_e0          # iteration-1 points -> share of E0's pie (share points)
k_points = 100.0 / pie_e2         # alternative: same price points, as a share of E2's pie
print(f"pie E0 {pie_e0:.4f}  pie E2 {pie_e2:.4f}  scale share {k_share:.4f}  scale points {k_points:.4f}")

cl = d["primary"]["clusters"]
sd_R = {s: float(np.std(list(v.values()), ddof=1)) for s, v in cl.items()}
print("iteration-1 R cluster-level SDs (points):", {s: round(v, 4) for s, v in sd_R.items()})
L_F = d["F_standins"]["L_F_differences"]
classic = ["boulware", "linear", "conceder", "hardliner", "split_difference", "tft_absolute", "tft_relative",
           "naive_acceptor", "bluffer_limit"]
sd_classic = float(np.std([L_F[k] for k in classic], ddof=1))
print(f"classic-baseline stand-in SD (points, per opponent): {sd_classic:.4f}")
delta1 = d["primary"]["estimate"]
print(f"iteration-1 Delta {delta1:.4f} points = {delta1 * k_share:.3f} share points (E0 pie); "
      f"CI {[round(x * k_share, 3) for x in d['primary']['ci']]}; m = 0.5 points = {0.5 * k_share:.3f} share points")


def scenario(name, sd, sizes, rho):
    return dict(name=name, sd=sd, sizes=sizes, rho=rho)


n_C, n_L, n_A, n_H = 12, 12, 10, 12
base_sizes = {"C": [2] * n_C, "L": [1] * n_L, "A": [1] * n_A, "H": [1] * n_H}
base_rho = {"C": 0.5, "L": 1.0, "A": 1.0, "H": 1.0}
SA = scenario("A (base): iteration-1 R cluster SDs; C from classic baselines",
              {"C": sd_classic * k_share, "L": sd_R["L_R"] * k_share, "A": sd_R["A_R"] * k_share,
               "H": sd_R["H_R"] * k_share}, base_sizes, base_rho)
fs = d["F_standins"]["plugin_sd"]
SB = scenario("B: iteration-1 F stand-ins (its own projection plug-ins)",
              {"C": fs["L_R"] * k_share, "L": fs["L_R"] * k_share, "A": fs["A_R"] * k_share, "H": fs["H_R"] * k_share},
              {"C": [2] * n_C, "L": [2] * n_L, "A": [4] * n_A, "H": [1] * n_H},
              {"C": 0.5, "L": 0.5, "A": 0.3, "H": 1.0})
SC = scenario("C: scenario A at half the spread (differences equal in price points, not in shares)",
              {s: v * 0.5 for s, v in SA["sd"].items()}, base_sizes, base_rho)
SD = scenario("D: scenario A at 1.5x the spread",
              {s: v * 1.5 for s, v in SA["sd"].items()}, base_sizes, base_rho)
SA8 = scenario("A with the L floor of 8 families", SA["sd"], {**base_sizes, "L": [1] * 8}, base_rho)

DELTAS = [0.0, 1.5, 3.0, round(delta1 * k_share, 2), 6.0]


def analytic_se(sc):
    scales = an.projection_scales(sc["sizes"], sc["rho"])
    V = 0.0
    den = 0.0
    for s, w in W.items():
        k = len(sc["sizes"][s])
        c = float(np.mean(scales[s] ** 2))
        term = w * w * (sc["sd"][s] ** 2) * c / k
        V += term
        den += term * term / (k - 1)
    return math.sqrt(V), V * V / den


def rates_at(sc, margin, deltas):
    """Same noise as power_projection (same seed and draw order), evaluated at several Delta."""
    rng = np.random.default_rng(SEED)
    scales = an.projection_scales(sc["sizes"], sc["rho"])
    noise = {}
    for s in an._ordered([s for s in W if s in scales and scales[s].size]):
        Z = rng.standard_normal((RUNS, scales[s].size))
        noise[s] = float(sc["sd"][s]) * scales[s][None, :] * Z
    out = {}
    for delta in deltas:
        lo, hi = an._bounds({s: delta + v for s, v in noise.items()}, W, an.ALPHA)
        out[delta] = an._rates(lo, hi, margin)
    return out


results = {}
for sc in (SA, SB, SC, SD, SA8):
    se, df = analytic_se(sc)
    print(f"\n=== {sc['name']}")
    print("   cluster-level SDs (share points):",
          {s: round(float(sc['sd'][s] * np.sqrt(np.mean(an.projection_scales(sc['sizes'], sc['rho'])[s] ** 2))), 3)
           for s in W})
    print(f"   expected SE of Delta {se:.3f} share points; Satterthwaite df ~ {df:.1f}; "
          f"95% half-width ~ {float(an.t_ppf(0.975, df)) * se:.2f}")
    for m in (1.5, 3.0):
        pp = an.power_projection(sc["sd"], sc["sizes"], seed=SEED, runs=RUNS, margin=m, weights=W,
                                 correlations=sc["rho"])
        ext = rates_at(sc, m, sorted(set(DELTAS + [m])))
        assert abs(ext[0.0]["no_meaningful_advantage"] - pp["p_no_meaningful_advantage_at_0"]) < 1e-12
        assert abs(ext[m]["superior"] - pp["p_superior_at_m"]) < 1e-12
        print(f"   m = {m}: power_projection -> P(no meaningful adv | 0) = {pp['p_no_meaningful_advantage_at_0']:.3f}, "
              f"P(Superior | m) = {pp['p_superior_at_m']:.3f}, P(Superior | 0) = {pp['p_superior_at_0']:.3f}, "
              f"P(no meaningful adv | m) = {pp['p_no_meaningful_advantage_at_m']:.3f}")
        for delta in DELTAS:
            r = ext[delta]
            print(f"      Delta = {delta:5.2f}: Superior {r['superior']:.3f}  no-meaningful-adv "
                  f"{r['no_meaningful_advantage']:.3f} (equivalent {r['equivalent']:.3f})  inconclusive "
                  f"{r['inconclusive']:.3f}")
        results[(sc["name"], m)] = dict(pp=pp, ext=ext, se=se, df=df)
    # minimum Delta with P(Superior) >= 0.8
    grid = np.round(np.arange(0.0, 12.01, 0.05), 2)
    ext = rates_at(sc, 1.5, list(grid))
    mde = next((float(g) for g in grid if ext[g]["superior"] >= 0.8), None)
    print(f"   smallest Delta with P(Superior) >= 0.80: {mde}")
