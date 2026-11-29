"""Theory benchmarks: research/theory_scoping.md section 4 (exact, non-Monte-Carlo numbers)."""
import contextlib
import io

import numpy as np
import pytest

from scoping_ref import SCRIPT
from negotiation import theory as th
from negotiation.core import EnvConfig

E0 = EnvConfig()


def test_first_best_e0():
    fb = th.first_best(E0)
    assert abs(fb["trade_rate"] - 0.495) < 1e-12        # doc: 49.5%
    assert abs(fb["surplus"] - 16.665) < 1e-12          # doc: 16.665


def test_virtual_values_e0():
    (v, fv, phi), (c, fc, gam) = th.virtual_values(E0)
    k = np.arange(100)
    np.testing.assert_allclose(phi, v - (99 - k))
    np.testing.assert_allclose(gam, c + k)
    np.testing.assert_allclose(fv, 0.01)


def test_second_best_e0():
    sb = th.second_best(E0)
    assert round(sb["surplus"], 2) == 14.20             # doc: 14.20
    assert round(sb["efficiency"], 3) == 0.852          # doc: 85.2% of first best
    assert round(sb["trade_prob"], 3) == 0.287          # doc: 28.7%
    assert abs(sb["budget_slack"]) < 1e-6               # budget constraint binds
    gap = sb["buyer_types"][:, None] - sb["seller_types"][None, :]
    Q = sb["Q"]
    assert (Q[gap >= 25] > 1 - 1e-6).all()              # trade iff v - c >= 25 ...
    assert (Q[gap < 24] < 1e-6).all()
    frac = (Q > 1e-6) & (Q < 1 - 1e-6)
    assert frac.sum() <= 1 and (gap[frac] == 24).all()  # ... with at most one fractional cell at 24


def test_second_best_matches_scoping_script_lp():
    src = SCRIPT.read_text()
    part = src[:src.index("# ---------- Chatterjee-Samuelson")]
    ns = {}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(part, str(SCRIPT), "exec"), ns)
    sb = th.second_best(E0)
    assert abs(sb["surplus"] - ns["sb_surplus"]) < 1e-6
    assert abs(sb["trade_prob"] - ns["sb_rate"]) < 1e-6


def test_second_best_continuous_limit_and_custom_grid():
    fine = EnvConfig(seller_cost_grid=tuple(np.arange(400) / 4 + 0.125),
                     buyer_value_grid=tuple(np.arange(400) / 4 + 0.125))
    sb = th.second_best(fine)
    assert abs(sb["surplus"] - 900 / 64) < 0.05 and abs(sb["trade_prob"] - 9 / 32) < 0.005


def test_chatterjee_samuelson_e0():
    cs = th.chatterjee_samuelson(E0)
    # Exact values (trade iff v - c >= 25): rate 2850/10000, surplus sum_d d(100-d)/10000 = 14.155
    # (doc: 28.5%, 14.15). Updated from round(., 2) == 14.15 when a float tie at v - c = 25 was fixed.
    assert abs(cs["trade_rate"] - 0.285) < 1e-12        # doc: 28.5% trades
    assert abs(cs["surplus"] - 14.155) < 1e-9           # doc: surplus 14.15
    assert abs(cs["buyer_gain"] - cs["seller_gain"]) < 0.01 and abs(cs["mean_price"] - 50) < 0.05
    # Continuous limit: trade iff v - c >= 25, rate 9/32, surplus 900/64.
    fine = EnvConfig(seller_cost_grid=tuple(np.arange(1000) / 10 + 0.05),
                     buyer_value_grid=tuple(np.arange(1000) / 10 + 0.05))
    cs = th.chatterjee_samuelson(fine)
    assert abs(cs["trade_rate"] - 9 / 32) < 0.002 and abs(cs["surplus"] - 900 / 64) < 0.02


def test_stahl():
    x = th.stahl_shares(20, 0.05)
    assert x[-1] == 1.0 and abs(x[-2] - 0.05) < 1e-12
    np.testing.assert_allclose(x[:-1], 1 - 0.95 * x[1:])
    assert abs(x[0] - th.stahl_first_share(20, 0.05)) < 1e-12
    assert round(x[0], 2) == 0.33                       # doc: x_1 ~= 0.33
    assert abs(x[0] - (0.513 - 0.95 ** 19 * 0.487)) < 1e-3
    assert th.stahl_shares(20, 0.0)[0] == 0.0           # q = 0: the last proposer (buyer) takes all
    assert abs(th.stahl_first_share(2001, 0.05) - th.rubinstein_share(0.05)) < 1e-12
    with pytest.raises(ValueError):
        th.stahl_shares(0, 0.1)


def test_nash_price():
    assert th.nash_bargaining_price(80.0, 20.0) == 50.0
    assert th.nash_bargaining_price(80.0, 20.0, beta=0.25) == 35.0
