"""Iteration-2 scoring: the shared API of the league and the control (research/iteration2_design.md,
sections 3 and 5). Everything is reported as a share of the pie (``negotiation.e2.share_pct``: 50% is an
even split of every deal) and, alongside, in price points (``*_points``).

* :func:`pool_value` -- U(d; P): role-averaged surplus against every pool member (both roles, n games
  each; common random numbers per member: both roles, and every entry scored against that member, use the
  member's engine seed), averaged over members within a cluster, clusters within a stratum, and strata with
  equal weights.
* :func:`adversarial_value` -- S_adv(d; attackers): d's share against c*, the attacker that earns the most
  for ITSELF against d (role-averaged); attackers within 0.5 share points of the best (paired) are tied and
  the tie goes to the lower d share (``S_adv_no_tie`` without the tie rule).
  All attackers share one engine seed, so their comparison is paired.
* :func:`selection_score` -- S2 = 0.5 U + 0.5 S_adv, with both results merged in.

Agreement round: the round (1-5) in which the accepted price was named, ``(end_turn - 1) // 2 + 1``
(the final response at turn T accepts the buyer's round-5 price). Efficiency: realized gains from trade
over first-best gains (both sides' surplus / pie).
"""
from __future__ import annotations

import hashlib
import math

import numpy as np

from .e2 import E2, expected_pie, share_pct
from .engine import play_matches

__all__ = ["member_seed", "attack_seed", "play_both_roles", "pool_value", "adversarial_value", "selection_score"]

_TAG_ADV = 0x5ADF


def _mix(seed: int, tag: int) -> int:
    return int(np.random.SeedSequence([int(seed), int(tag)]).generate_state(1, dtype=np.uint32)[0] >> 1)


def _stable(text: str) -> int:
    return int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "little")


def member_seed(seed: int, stratum, cluster, name: str) -> int:
    """Engine seed of one pool member: stable under reordering or growth of the pool."""
    return _mix(seed, _stable(f"pool/{stratum}/{cluster}/{name}"))


def attack_seed(seed: int) -> int:
    """The engine seed shared by every attacker in :func:`adversarial_value`."""
    return _mix(seed, _TAG_ADV)


def _se(x) -> float:
    x = np.asarray(x, np.float64)
    return float(x.std(ddof=1) / math.sqrt(x.size)) if x.size > 1 else float("nan")


def play_both_roles(a, b, config=E2, n: int = 2000, seed: int = 0) -> dict:
    """a against b in both roles on one engine seed (CRN). Per-match arrays pair match i of the two role
    orders. Payoffs in price points: ``a_match`` = a's role-averaged surplus per match, ``b_match`` = b's."""
    rs = play_matches(a, b, config, n, seed)          # a sells
    rb = play_matches(b, a, config, n, seed)          # a buys
    a_s, a_b = rs.seller_payoff.mean(axis=1), rb.buyer_payoff.mean(axis=1)
    b_s, b_b = rs.buyer_payoff.mean(axis=1), rb.seller_payoff.mean(axis=1)
    deals = np.concatenate([rs.deal.ravel(), rb.deal.ravel()])
    ends = np.concatenate([rs.end_turn.ravel(), rb.end_turn.ravel()])
    real = rs.realized_surplus.sum() + rb.realized_surplus.sum()
    fb = rs.first_best_surplus.sum() + rb.first_best_surplus.sum()
    return dict(a_match=0.5 * (a_s + a_b), b_match=0.5 * (b_s + b_b),
                a_seller=float(a_s.mean()), a_buyer=float(a_b.mean()),
                b_seller=float(b_b.mean()), b_buyer=float(b_s.mean()),     # b's surplus in b's role
                deal_rate=float(deals.mean()), efficiency=float(real / fb) if fb > 0 else float("nan"),
                mean_round=float(((ends[deals] - 1) // 2 + 1).mean()) if deals.any() else float("nan"),
                invalid_a=int(rs.invalid_seller + rb.invalid_buyer),
                ir_violations_a=int(rs.ir_violations_seller + rb.ir_violations_buyer),
                invalid_b=int(rs.invalid_buyer + rb.invalid_seller))


def _weights(pool) -> np.ndarray:
    """Member weights: equal over strata present, clusters within a stratum, members within a cluster."""
    strata = {}
    for st, cl, _ in pool:
        strata.setdefault(st, {}).setdefault(cl, 0)
        strata[st][cl] += 1
    return np.array([1.0 / len(strata) / len(strata[st]) / strata[st][cl] for st, cl, _ in pool])


def _wmean(x, w) -> float:
    x, w = np.asarray(x, np.float64), np.asarray(w, np.float64)
    ok = np.isfinite(x)
    return float((x[ok] * w[ok]).sum() / w[ok].sum()) if ok.any() and w[ok].sum() > 0 else float("nan")


def pool_value(spec, pool, config=E2, n: int = 5000, seed: int = 0) -> dict:
    """U(spec; pool) with ``pool`` a list of (stratum, cluster, StrategySpec). Returns ``U`` (share %),
    ``U_points``, ``per_stratum`` and ``per_cluster`` (share %; cluster keys "stratum/cluster"),
    ``per_member`` (list of dicts), and ``deal_rate``, ``efficiency``, ``mean_round`` aggregated with the
    same weights as U. Also ``U_se`` (simulation SE, share %) and ``consistency`` (the worst stratum share)."""
    pool = list(pool)
    if not pool:
        raise ValueError("empty pool")
    w = _weights(pool)
    rows = []
    for (st, cl, m), wm in zip(pool, w):
        r = play_both_roles(spec, m, config, n, member_seed(seed, st, cl, m.name))
        u = float(r["a_match"].mean())
        rows.append(dict(stratum=st, cluster=cl, name=m.name, weight=float(wm), U=float(share_pct(u, config)),
                         U_points=u, U_se=float(share_pct(_se(r["a_match"]), config)),
                         seller=float(share_pct(r["a_seller"], config)), buyer=float(share_pct(r["a_buyer"], config)),
                         opp=float(share_pct(r["b_match"].mean(), config)), deal_rate=r["deal_rate"],
                         efficiency=r["efficiency"], mean_round=r["mean_round"], invalid=r["invalid_a"],
                         ir_violations=r["ir_violations_a"], n=int(n)))
    pts = np.array([r["U_points"] for r in rows])
    U_points = float((w * pts).sum())
    per_cluster, per_stratum = {}, {}
    for st in dict.fromkeys(r["stratum"] for r in rows):
        cls = []
        for cl in dict.fromkeys(r["cluster"] for r in rows if r["stratum"] == st):
            v = float(np.mean([r["U"] for r in rows if r["stratum"] == st and r["cluster"] == cl]))
            per_cluster[f"{st}/{cl}"] = v
            cls.append(v)
        per_stratum[st] = float(np.mean(cls))
    se = math.sqrt(sum((r["weight"] * r["U_se"]) ** 2 for r in rows))
    return dict(U=float(share_pct(U_points, config)), U_points=U_points, per_stratum=per_stratum,
                per_cluster=per_cluster, per_member=rows,
                deal_rate=_wmean([r["deal_rate"] for r in rows], w),
                efficiency=_wmean([r["efficiency"] for r in rows], w),
                mean_round=_wmean([r["mean_round"] for r in rows], w),
                U_se=se, consistency=min(per_stratum.values()))


TIE_SHARE = 0.5      # protocol review: attackers within 0.5 share points of the best attacker payoff are tied


def adversarial_value(spec, attackers, config=E2, n: int = 2000, seed: int = 0, exclude=None) -> dict:
    """S_adv(spec; attackers): spec's share against c*, the attacker that earns the most for ITSELF
    (role-averaged). Tie rule (protocol review): every attacker whose own payoff is within ``TIE_SHARE`` = 0.5
    share points of the best (paired difference; one engine seed for all attackers, so common random numbers),
    whatever n, is tied, and among the tied the one with the lowest spec share is c*. ``S_adv_no_tie`` is
    spec's share against the plain argmax. ``exclude``: attacker names that never count (e.g. those written by
    spec's own agent). ``per_attacker`` rows hold both sides' shares, SEs, per-role numbers and deal stats."""
    excl = set(exclude or ())
    attackers = [a for a in attackers if a.name not in excl]
    if not attackers:
        raise ValueError("no attackers (after exclusions)")
    s = attack_seed(seed)
    res = [play_both_roles(a, spec, config, n, s) for a in attackers]
    own = np.array([r["a_match"].mean() for r in res])
    b = int(np.argmax(own))
    tol = TIE_SHARE * expected_pie(config) / 100.0                    # 0.5 share points, in price points
    rows, tied = [], []
    for i, (a, r) in enumerate(zip(attackers, res)):
        diff = res[b]["a_match"] - r["a_match"]
        t = bool(diff.mean() <= tol + 1e-12)
        if t:
            tied.append(i)
        rows.append(dict(name=a.name, attacker=float(share_pct(r["a_match"].mean(), config)),
                         d=float(share_pct(r["b_match"].mean(), config)),
                         attacker_se=float(share_pct(_se(r["a_match"]), config)),
                         d_se=float(share_pct(_se(r["b_match"]), config)),
                         attacker_seller=float(share_pct(r["a_seller"], config)),
                         attacker_buyer=float(share_pct(r["a_buyer"], config)),
                         d_seller=float(share_pct(r["b_seller"], config)), d_buyer=float(share_pct(r["b_buyer"], config)),
                         gap_to_best=float(share_pct(diff.mean(), config)), gap_se=float(share_pct(_se(diff), config)),
                         tied=t, deal_rate=r["deal_rate"], efficiency=r["efficiency"], mean_round=r["mean_round"],
                         invalid_attacker=r["invalid_a"]))
    ci = min(tied, key=lambda i: rows[i]["d"])
    return dict(S_adv=rows[ci]["d"], cstar=rows[ci]["name"], per_attacker=rows, S_adv_se=rows[ci]["d_se"],
                S_adv_points=float(res[ci]["b_match"].mean()), S_adv_no_tie=rows[b]["d"],
                cstar_no_tie=rows[b]["name"], excluded=sorted(excl), n=int(n), seed=s)


def selection_score(spec, pool, attackers, config=E2, n: int = 5000, seed: int = 0, exclude=None) -> dict:
    """S2 = 0.5 U(spec; pool) + 0.5 S_adv(spec; attackers), with both results merged in (``S2_se`` assumes
    the two parts independent: they use different engine seeds)."""
    pv = pool_value(spec, pool, config, n, seed)
    av = adversarial_value(spec, attackers, config, n, seed, exclude)
    out = dict(S2=0.5 * pv["U"] + 0.5 * av["S_adv"], S2_se=0.5 * math.hypot(pv["U_se"], av["S_adv_se"]))
    out.update(pv)
    out.update(av)
    return out
