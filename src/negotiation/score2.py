"""TEMPORARY minimal score2 (written by the league builder; replace with the score2 builder's module).

Iteration-2 scores (research/iteration2_design.md sections 3 and 5), on the share-of-pie scale
(``negotiation.e2.share_pct``). Only the API the league engine needs:

* ``pool_value(spec, pool, config, n, seed)``: U(d; pool). ``pool`` is a list of
  ``(stratum, cluster, StrategySpec)``. Each member is played in both roles (``n`` matches per role,
  engine seed ``seed`` for every pairing: common random numbers). Members are averaged within their
  cluster, clusters within their stratum, and the present strata with equal weights (1/4 each when all
  four are present). Returns ``{"U", "U_se", "per_stratum", "per_cluster", "per_opponent", "deal_rate",
  "efficiency", "mean_round"}``.
* ``adversarial_value(spec, attackers, config, n, seed, exclude=())``: S_adv(d). c* is the attacker with
  the highest OWN share against d; attackers within ``TIE_POINTS`` = 0.5 share points of that best own share
  tie, and the tie goes to the lower d share. ``exclude``: attacker names left out (e.g. those written by
  d's own agent). Returns ``{"S_adv", "S_adv_se", "cstar", "S_adv_no_tie", "cstar_no_tie" (pure argmax of
  the attacker's own share), "per_attacker": {name: {"own", "own_se", "d", "d_se", "deal_rate"}}}``.
* ``selection_score(spec, pool, attackers, config, n, seed)``: S2 = 0.5 U + 0.5 S_adv, plus both results.

Rounds: a deal at turn t is in round t // 2 + 1 (the seller's final response, turn T, is round T / 2).
"""
from __future__ import annotations

import math

import numpy as np

from .e2 import E2, expected_pie
from .engine import play_matches

__all__ = ["pool_value", "adversarial_value", "selection_score", "pair_shares"]

TEMPORARY = True
TIE_POINTS = 0.5                 # attacker own shares within this many share points are tied


def _se(x) -> float:
    x = np.asarray(x, float)
    return float(x.std(ddof=1) / math.sqrt(x.size)) if x.size > 1 else float("nan")


def pair_shares(a, b, config=E2, n: int = 2000, seed: int = 0) -> dict:
    """a against b in both roles (CRN). Per-match share series of a and of b (role-averaged), plus deal
    statistics pooled over both roles."""
    pie = expected_pie(config)
    rs = play_matches(a, b, config, n, seed)      # a sells
    rb = play_matches(b, a, config, n, seed)      # a buys
    a_m = 50.0 * (rs.seller_payoff.mean(axis=1) + rb.buyer_payoff.mean(axis=1)) / pie
    b_m = 50.0 * (rs.buyer_payoff.mean(axis=1) + rb.seller_payoff.mean(axis=1)) / pie
    deal = np.concatenate([rs.deal.ravel(), rb.deal.ravel()])
    turns = np.concatenate([rs.end_turn.ravel(), rb.end_turn.ravel()])[deal]
    real = float(rs.realized_surplus.sum() + rb.realized_surplus.sum())
    fb = float(rs.first_best_surplus.sum() + rb.first_best_surplus.sum())
    T = config.T
    rounds = np.minimum(turns // 2 + 1, T // 2)
    return {"a": a_m, "b": b_m,
            "a_seller": float(100.0 * rs.seller_payoff.mean() / pie),
            "a_buyer": float(100.0 * rb.buyer_payoff.mean() / pie),
            "deal_rate": float(deal.mean()), "efficiency": real / fb if fb > 0 else float("nan"),
            "mean_round": float(rounds.mean()) if rounds.size else float("nan"),
            "n_deals": int(deal.sum()), "rounds_sum": float(rounds.sum()), "real": real, "fb": fb,
            "invalid": int(rs.invalid_seller + rb.invalid_buyer),
            "ir_violations": int(rs.ir_violations_seller + rb.ir_violations_buyer)}


def pool_value(spec, pool, config=E2, n: int = 5000, seed: int = 0) -> dict:
    series, per_opp = {}, {}
    nd = rs_sum = real = fb = 0.0
    n_games = 0
    for stratum, cluster, opp in pool:
        r = pair_shares(spec, opp, config, n, seed)
        series.setdefault(stratum, {}).setdefault(cluster, []).append(r["a"])
        per_opp[opp.name] = float(r["a"].mean())
        nd += r["n_deals"]
        rs_sum += r["rounds_sum"]
        real += r["real"]
        fb += r["fb"]
        n_games += 2 * int(n)
    per_cluster, strata_series = {}, {}
    for s, clusters in series.items():
        cl = {c: np.mean(v, axis=0) for c, v in clusters.items()}
        for c, x in cl.items():
            per_cluster[f"{s}/{c}"] = float(x.mean())
        strata_series[s] = np.mean(list(cl.values()), axis=0)
    total = np.mean(list(strata_series.values()), axis=0)
    return {"U": float(total.mean()), "U_se": _se(total),
            "per_stratum": {s: float(x.mean()) for s, x in sorted(strata_series.items())},
            "per_cluster": dict(sorted(per_cluster.items())), "per_opponent": per_opp,
            "deal_rate": nd / n_games if n_games else float("nan"),
            "efficiency": real / fb if fb > 0 else float("nan"),
            "mean_round": rs_sum / nd if nd else float("nan")}


def adversarial_value(spec, attackers, config=E2, n: int = 2000, seed: int = 0, exclude=()) -> dict:
    per = {}
    exclude = set(exclude or ())
    for c in attackers:
        if c.name in exclude:
            continue
        r = pair_shares(c, spec, config, n, seed)
        per[c.name] = {"own": float(r["a"].mean()), "own_se": _se(r["a"]), "d": float(r["b"].mean()),
                       "d_se": _se(r["b"]), "deal_rate": r["deal_rate"]}
    if not per:
        raise ValueError("adversarial_value needs at least one attacker")
    best = max(per, key=lambda k: (per[k]["own"], -per[k]["d"], k))
    tied = [k for k in per if per[k]["own"] >= per[best]["own"] - TIE_POINTS]
    cstar = min(tied, key=lambda k: (per[k]["d"], -per[k]["own"], k))
    return {"S_adv": per[cstar]["d"], "S_adv_se": per[cstar]["d_se"], "cstar": cstar,
            "S_adv_no_tie": per[best]["d"], "cstar_no_tie": best, "per_attacker": per}


def selection_score(spec, pool, attackers, config=E2, n: int = 5000, seed: int = 0) -> dict:
    u = pool_value(spec, pool, config, n, seed)
    a = adversarial_value(spec, attackers, config, n, seed)
    return {"S2": 0.5 * u["U"] + 0.5 * a["S_adv"], "pool": u, "adversarial": a}
