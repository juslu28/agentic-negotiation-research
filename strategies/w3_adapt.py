"""W3Adapt: model-based adaptive delegate (w3, generation 0).

Mechanisms (records.md ideas 1, 2, 3, 8, 14, 16):
* Opens at the own extreme (anchoring; the seller's opening is free).
* Fits a family of Faratin curves ``o(tau) = E + (R - E) * tau**(1/psi)`` (E = the
  opponent's extreme price, psi on a fixed grid, R by least squares) to the opponent's
  offers, with Bayesian weights over psi. This gives the opponent's reservation R and
  its predicted future offers.
* Planner: compares accepting now with matching the opponent's predicted offer at
  each future turn (an AC_next opponent accepts an offer equal to its own next
  counter), discounted by the breakdown survival (1 - q) per rejection, and with the
  buyer's final take-it-or-leave-it offer at the inferred reservation.
* Threshold acceptance (fraction of the own room, falling with the clock), a stall
  rule (accept, or meet halfway, when the opponent stops moving), and a probe offer
  at the inferred reservation (acceptor-type opponents take it).
* Buyer's last offer: inferred seller reservation (+ margin), or the prior-optimal
  take-it-or-leave-it price when the seller revealed nothing.
Uses only public parameters, its own value and the offers of the current game.
"""
from __future__ import annotations

import numpy as np

from negotiation.core import NO_PRICE, SELLER, Strategy
from negotiation.strategy_utils import make_actions

PSIS = (0.1, 0.15, 0.2, 0.3, 0.45, 0.7, 1.0, 1.5, 2.2, 3.3, 5.0, 8.0)

DEFAULTS = (
    ("b_open", 0.0),        # buyer's first bid as a fraction of its own reservation
    ("thr_hi", 0.8),        # accept if own surplus >= thr(t) * room, thr from thr_hi to thr_lo
    ("thr_lo", 0.3),
    ("thr_pow", 1.0),
    ("plan_w", 1.0),        # accept if own surplus >= plan_w * best planned future value
    ("sigma", 1.5),         # fit noise in points (E0 units)
    ("min_move", 3.0),      # opponent must have left its extreme by this many points to trust the fit
    ("fit_tol", 2.5),       # max RMS residual (points) of the best psi to trust the fit
    ("stall_eps", 0.5),     # stalled: the opponent moved <= stall_eps over its last 2 offers
    ("stall_acc", 0.15),    # accept a stalled opponent's offer if surplus >= stall_acc * room
    ("stall_step", 0.5),    # stalled and not accepting: move this fraction of the gap
    ("probe", 1.0),         # 1: offer at the inferred reservation when the fit is trusted
    ("probe_margin", 1.0),
    ("tioli_margin", 1.0),  # buyer's final bid = inferred seller reservation + margin
    ("ask_margin", 1.0),    # seller's last ask = inferred buyer reservation - margin
    ("commit", 0.0),        # seller's final response: accept iff surplus >= commit * room
    ("open_acc", 0.35),     # buyer at t = 1: accept a non-extreme opening if surplus >= open_acc * room
    ("thr_trust", 0.0),     # 1: the threshold rule also applies when the curve fit is trusted
)


class W3Adapt(Strategy):
    name = "w3_adapt"

    def __init__(self, **kw):
        p = dict(DEFAULTS)
        for k, v in kw.items():
            if k not in p:
                raise ValueError(f"unknown parameter {k}")
            p[k] = float(v)
        self.p = p

    # -- lifecycle -------------------------------------------------------------
    def reset_match(self, info) -> None:
        super().reset_match(info)
        cfg = self.config
        self.seller = self.role == SELLER
        self.s = 1 if self.seller else -1
        self.pmin, self.pmax = int(cfg.price_min), int(cfg.price_max)
        self.sc = (cfg.price_max - cfg.price_min) / 100.0
        self.T = int(cfg.T)
        self.surv = 1.0 - float(cfg.q)
        self.e = self.pmax if self.seller else self.pmin        # own extreme
        self.eo = self.pmin if self.seller else self.pmax       # opponent's extreme
        par = 1 if self.seller else 0                           # opponent's offer parity
        self.opp_turns = np.arange(par, self.T, 2)
        clocks = self.opp_turns / (self.T - 1.0)
        psis = np.asarray(PSIS, dtype=np.float64)
        self.F = clocks[None, :] ** (1.0 / psis[:, None])       # [K, J]
        if self.seller:   # buyer reservations floor(v)
            r_opp = np.floor(np.asarray(cfg.value_grid, dtype=np.float64) + 1e-9)
        else:             # seller reservations ceil(c)
            r_opp = np.ceil(np.asarray(cfg.cost_grid, dtype=np.float64) - 1e-9)
        self.prices = np.arange(self.pmin, self.pmax + 1)
        if self.seller:   # P(r_opp >= price)
            self.cdf = (r_opp[None, :] >= self.prices[:, None]).mean(axis=1)
        else:             # P(r_opp <= price)
            self.cdf = (r_opp[None, :] <= self.prices[:, None]).mean(axis=1)

    def start_game(self, start) -> None:
        super().start_game(start)
        v = np.asarray(self.value, dtype=np.float64)
        self.v = v
        self.r = (np.ceil(v - 1e-9) if self.seller else np.floor(v + 1e-9)).astype(np.int64)
        self.hopeless = (self.r > self.pmax) if self.seller else (self.r < self.pmin)
        self.room = np.maximum(self.s * (self.e - v), 1e-9)
        self.last_my = np.full(self.n, self.e, np.int64)

    # -- helpers -----------------------------------------------------------------
    def u(self, price):
        price = np.asarray(price, dtype=np.float64)
        v = self.v[:, None] if price.ndim == 2 else self.v
        return self.s * (price - v)

    def own_round(self, x):
        x = np.asarray(x, dtype=np.float64)
        return (np.ceil(x - 1e-9) if self.seller else np.floor(x + 1e-9)).astype(np.int64)

    def opp_round(self, x):
        """Round in the opponent's favour (so an AC_next opponent accepts)."""
        x = np.asarray(x, dtype=np.float64)
        return (np.floor(x + 1e-9) if self.seller else np.ceil(x - 1e-9)).astype(np.int64)

    def ir_clip(self, price):
        price = np.clip(price, self.pmin, self.pmax)
        return np.maximum(price, self.r) if self.seller else np.minimum(price, self.r)

    def reply(self, offer, accept):
        offer = self.ir_clip(np.asarray(offer, dtype=np.int64)).astype(np.int64)
        accept = np.asarray(accept, bool) & ~self.hopeless
        self.last_my = np.where(accept, self.last_my, offer)
        return make_actions(offer, accept=accept, walk=self.hopeless)

    def prior_tioli(self, bound):
        """Buyer: argmax_p (v - p) P(r_s <= p | r_s <= bound). Seller: argmax (p - c) P(r_b >= p | r_b >= bound)."""
        P = self.prices.astype(np.float64)[None, :]
        cdf = self.cdf[None, :]
        bi = np.clip(np.asarray(bound, dtype=np.int64) - self.pmin, 0, self.prices.size - 1)
        norm = np.maximum(self.cdf[bi], 1e-12)[:, None]
        gain = self.s * (P - self.v[:, None])
        if self.seller:
            feas = P >= np.asarray(bound)[:, None]
        else:
            feas = P <= np.asarray(bound)[:, None]
        obj = np.where((gain >= 0) & feas, gain * cdf / norm, -1.0)
        idx = obj.argmax(axis=1)
        return self.prices[idx], obj.max(axis=1)

    # -- policy ------------------------------------------------------------------
    def act(self, obs):
        p, s, n, t, T = self.p, self.s, self.n, obs.t, self.T
        stand = obs.standing
        has = stand != NO_PRICE
        u_st = self.u(stand)
        ir_st = has & (u_st >= 0) & ~self.hopeless
        if obs.final_response:
            acc = ir_st & (u_st >= p["commit"] * self.room)
            return make_actions(np.zeros(n, np.int64), accept=acc, walk=~acc)
        if t == 0:
            return self.reply(np.full(n, self.e, np.int64), np.zeros(n, bool))

        par = 1 if self.seller else 0
        O = obs.offers[:, par:t:2].astype(np.float64)          # opponent offers so far [n, m]
        m = O.shape[1]
        if m == 0:   # cannot happen for t >= 1
            return self.reply(np.full(n, self.e, np.int64), np.zeros(n, bool))
        if t == 1:   # buyer's first bid
            first = self.own_round(self.pmin + p["b_open"] * (self.r - self.pmin))
            off_ext = np.abs(stand - self.eo) > 0.5
            acc = ir_st & ((u_st >= self._thr(t) * self.room) | (off_ext & (u_st >= p["open_acc"] * self.room)))
            return self.reply(first, acc)

        # ---- fit the Faratin family to the opponent's offers --------------------
        F = self.F[:, :m]
        D = O - self.eo
        den = (F * F).sum(axis=1)
        okk = den > 1e-12
        dsafe = np.where(okk, den, 1.0)
        num = D @ F.T                                            # [n, K]
        A = np.where(okk[None, :], num / dsafe[None, :], 0.0)
        sse = (D * D).sum(axis=1)[:, None] - np.where(okk[None, :], num * num / dsafe[None, :], 0.0)
        sse = np.where(okk[None, :], np.maximum(sse, 0.0), np.inf)
        best = sse.min(axis=1)
        sig = p["sigma"] * self.sc
        finite = np.isfinite(best)
        ll = np.where(finite[:, None], -(sse - np.where(finite, best, 0.0)[:, None]) / (2.0 * sig * sig), 0.0)
        w = np.exp(np.where(np.isfinite(ll), ll, -1e9))
        w /= w.sum(axis=1, keepdims=True)
        R = self.eo + A
        if self.seller:      # opponent buys: its reservation is at least its best bid
            R = np.clip(R, O.max(axis=1)[:, None], self.pmax)
        else:
            R = np.clip(R, self.pmin, O.min(axis=1)[:, None])
        Ac = R - self.eo
        R_hat = (w * R).sum(axis=1)
        pred = self.eo + np.einsum("nk,nk,kj->nj", w, Ac, self.F)   # [n, J] predicted opponent offers
        dev = s * (O[:, -1] - self.eo)                          # how far the opponent left its extreme
        rmse = np.sqrt(np.where(finite, best, 1e9) / m)
        n_inf = (np.abs(O - self.eo) > 0.5).sum(axis=1)
        not_extreme = np.abs(O[:, -1] - self.eo) > 0.5
        eps = p["stall_eps"] * self.sc
        stall1 = not_extreme & (np.abs(O[:, -1] - O[:, -2]) <= eps) if m >= 2 else np.zeros(n, bool)
        stall2 = not_extreme & (np.abs(O[:, -1] - O[:, -3]) <= eps) if m >= 3 else np.zeros(n, bool)
        trust = (finite & (dev >= p["min_move"] * self.sc) & (rmse <= p["fit_tol"] * self.sc)
                 & (n_inf >= 2) & ~stall1)

        # ---- planner values -----------------------------------------------------
        fut = self.opp_turns > t
        steps = (self.opp_turns - t).astype(np.float64)
        vals = (self.surv ** steps)[None, :] * self.u(pred)          # matching value per future opp turn
        vals = np.where(fut[None, :], vals, -np.inf)
        V_fut = vals.max(axis=1)
        j_best = vals.argmax(axis=1)
        nxt = int(np.searchsorted(self.opp_turns, t + 1)) if (t + 1) <= self.opp_turns[-1] else -1

        # buyer's final take-it-or-leave-it
        if not self.seller:
            bid_fit = self.ir_clip(self.opp_round(R_hat + p["tioli_margin"] * self.sc))
            bound = np.clip(O.min(axis=1).astype(np.int64), self.pmin, self.pmax)
            bid_pri, val_pri = self.prior_tioli(bound)
            bid_fin = np.where(trust, bid_fit, bid_pri)
            V_fin = np.where(trust, self.u(bid_fin), val_pri) * self.surv ** (T - t)
            V_fut = np.maximum(V_fut, V_fin)
        else:
            bid_fin = None

        # ---- acceptance -----------------------------------------------------------
        thr_ok = u_st >= self._thr(t) * self.room
        plan_ok = u_st >= p["plan_w"] * V_fut
        acc = np.where(trust, plan_ok | (thr_ok & (p["thr_trust"] > 0)), thr_ok)
        acc |= stall1 & (u_st >= p["stall_acc"] * self.room)

        # ---- offers ----------------------------------------------------------------
        offer = self.last_my.copy()                             # hold: never retract by default
        if self.seller and t == T - 2:                          # my last ask
            ask = self.opp_round(R_hat - p["ask_margin"] * self.sc)
            offer = np.where(trust, ask, offer)
        elif (not self.seller) and t == T - 1:                  # my last bid
            offer = bid_fin
            acc |= u_st >= V_fin
        else:
            if nxt >= 0:
                match = self.opp_round(pred[:, nxt])
                use_match = trust & (j_best == nxt)
                offer = np.where(use_match, match, offer)
            else:
                use_match = np.zeros(n, bool)
            if p["probe"] > 0:      # an offer at the inferred reservation (acceptors take it)
                pr = self.opp_round(R_hat - s * p["probe_margin"] * self.sc)
                offer = np.where(trust & ~use_match, pr, offer)
            meet = self.own_round(self.last_my + p["stall_step"] * (stand - self.last_my))
            offer = np.where(stall2 & ~trust & has, meet, offer)
        # never offer something worse for me than the standing offer I could accept
        acc |= has & (s * (stand - offer) >= 0)
        acc &= ir_st
        return self.reply(offer, acc)

    def _thr(self, t):
        p = self.p
        x = min(max(t / (self.T - 1.0), 0.0), 1.0) ** p["thr_pow"]
        return p["thr_hi"] + (p["thr_lo"] - p["thr_hi"]) * x
